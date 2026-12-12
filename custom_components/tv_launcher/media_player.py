"""One media player per TV: browse and search streaming catalogs, then start a title."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from homeassistant.components.media_player import (
    BrowseError,
    BrowseMedia,
    MediaClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    SearchError,
    SearchMedia,
    SearchMediaQuery,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from . import TvLauncherConfigEntry
from .api import TV, Title, TmdbError
from .api.tmdb import CATEGORY_KEYS, MEDIA_TYPES
from .const import CONF_TV, SUBENTRY_TV
from .launcher import TvLauncherData, async_play_title, tv_device_info
from .media_ids import ALL, MediaId, parse_media_id
from .providers import ProviderError

TYPE_TITLES = {"movie": "Filme", "tv": "Serien"}
CATEGORY_TITLES = {
    "popular": "Beliebt",
    "new": "Neu",
    "top_rated": "Bestbewertet",
}
ALL_TITLE = "Alle Dienste"

_STATES = {s.value: s for s in MediaPlayerState}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TvLauncherConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_TV:
            continue
        async_add_entities(
            [TvLauncherPlayer(entry.runtime_data, subentry)],
            config_subentry_id=subentry.subentry_id,
        )


class TvLauncherPlayer(MediaPlayerEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_supported_features = (
        MediaPlayerEntityFeature.BROWSE_MEDIA
        | MediaPlayerEntityFeature.PLAY_MEDIA
        | MediaPlayerEntityFeature.SEARCH_MEDIA
    )

    def __init__(self, data: TvLauncherData, subentry: ConfigSubentry) -> None:
        self._data = data
        self._tv: str = subentry.data[CONF_TV]
        self._attr_unique_id = subentry.subentry_id
        self._attr_device_info = tv_device_info(subentry)
        self._attr_extra_state_attributes = {"tv_entity_id": self._tv}

    async def async_added_to_hass(self) -> None:
        self._sync_state()
        self.async_on_remove(
            async_track_state_change_event(self.hass, [self._tv], self._on_tv_change)
        )

    @callback
    def _on_tv_change(self, event: Event[EventStateChangedData]) -> None:
        self._sync_state()
        self.async_write_ha_state()

    @callback
    def _sync_state(self) -> None:
        """Mirror the TV's power state so dashboards show whether it is on."""
        state = self.hass.states.get(self._tv)
        self._attr_state = _STATES.get(state.state) if state else None

    # Scopes ---------------------------------------------------------------------

    def _scope_title(self, scope: str) -> str:
        if scope == ALL:
            return ALL_TITLE
        service = self._data.selected(scope)
        return service.name if service else scope

    def _scope_provider_ids(self, scope: str, error: type[Exception]) -> list[int]:
        if scope == ALL:
            return self._data.service_ids
        if service := self._data.selected(scope):
            return [service.tmdb_id]
        raise error(f"Streaming service {scope} is not selected")

    def _root(self) -> BrowseMedia:
        scopes = [s.key for s in self._data.services]
        if len(scopes) > 1:
            scopes.insert(0, ALL)
        return _folder(
            MediaId(),
            "TV Launcher",
            [_folder(MediaId(s), self._scope_title(s)) for s in scopes],
        )

    def _scope_folder(self, scope: str) -> BrowseMedia:
        return _folder(
            MediaId(scope),
            self._scope_title(scope),
            [
                _folder(
                    MediaId(scope, media_type=media_type, category=category),
                    f"{TYPE_TITLES[media_type]}: {CATEGORY_TITLES[category]}",
                )
                for media_type in MEDIA_TYPES
                for category in CATEGORY_KEYS
            ],
        )

    async def _title_items(
        self,
        scope: str,
        titles: Sequence[Title],
        providers: Sequence[set[int] | None] | None = None,
    ) -> list[BrowseMedia]:
        """Playable items; in the "all" scope each names the service it starts on."""
        if scope != ALL:
            return [_title_item(scope, t) for t in titles]
        if providers is None:
            providers = await self._data.tmdb.providers_for(titles)
        items = []
        for title, found in zip(titles, providers, strict=True):
            service = self._data.pick(found)
            # Unknown here (lookup failed): picked again when played.
            items.append(_title_item(service.key if service else ALL, title))
        return items

    # Browsing ---------------------------------------------------------------

    async def async_browse_media(
        self,
        media_content_type: MediaType | str | None = None,
        media_content_id: str | None = None,
    ) -> BrowseMedia:
        try:
            mid = parse_media_id(media_content_id)
        except ValueError as err:
            raise BrowseError(str(err)) from err

        if mid.scope is None:
            return self._root()
        provider_ids = self._scope_provider_ids(mid.scope, BrowseError)
        if mid.is_title:
            raise BrowseError(f"Not a folder: {media_content_id}")
        if mid.is_search:
            return await self._browse_search(mid.scope, mid.query or "", mid.page)
        if mid.category is None:
            return self._scope_folder(mid.scope)
        if mid.category not in CATEGORY_KEYS:
            raise BrowseError(f"Unknown category: {mid.category}")

        media_type = mid.media_type or "movie"
        try:
            page = await self._data.tmdb.discover(
                provider_ids, media_type, mid.category, mid.page
            )
        except TmdbError as err:
            raise BrowseError(f"TMDB: {err}") from err

        children = await self._title_items(mid.scope, page.titles)
        if page.has_more:
            children.append(
                _folder(
                    MediaId(mid.scope, media_type=media_type, category=mid.category, page=mid.page + 1),
                    "Mehr …",
                )
            )
        title = (
            f"{self._scope_title(mid.scope)}: {TYPE_TITLES[media_type]}, "
            f"{CATEGORY_TITLES[mid.category]}"
        )
        if mid.page > 1:
            title += f" (Seite {mid.page})"
        return _folder(mid, title, children)

    async def _browse_search(self, scope: str, query: str, page: int) -> BrowseMedia:
        """Movies and series in the selected services' whole catalog (server side, via TMDB)."""
        mid = MediaId(scope, category="search", page=page, query=query)
        matches, next_page = await self._search(scope, query, BrowseError, start_page=page)
        children = await self._title_items(
            scope, [t for t, _ in matches], [found for _, found in matches]
        )
        if next_page is not None:
            children.append(
                _folder(MediaId(scope, category="search", page=next_page, query=query), "Mehr …")
            )
        return _folder(mid, f"{self._scope_title(scope)}: {_search_title(query)}", children)

    async def _search(
        self, scope: str, query: str, error: type[Exception], **kwargs: Any
    ) -> tuple[list[tuple[Title, set[int]]], int | None]:
        provider_ids = self._scope_provider_ids(scope, error)
        try:
            return await self._data.tmdb.search_on_providers(query, provider_ids, **kwargs)
        except TmdbError as err:
            raise error(f"TMDB: {err}") from err

    async def async_search_media(self, query: SearchMediaQuery) -> SearchMedia:
        scope = ALL
        try:
            requested = parse_media_id(query.media_content_id).scope
        except ValueError:
            requested = None
        if requested and self._data.selected(requested):
            scope = requested
        matches, _ = await self._search(scope, query.search_query, SearchError)
        items = await self._title_items(
            scope, [t for t, _ in matches], [found for _, found in matches]
        )
        return SearchMedia(result=items)

    # Playing ----------------------------------------------------------------

    async def async_play_media(
        self, media_type: MediaType | str, media_id: str, **kwargs: Any
    ) -> None:
        try:
            mid = parse_media_id(media_id)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        if not mid.is_title or mid.scope is None or mid.media_type is None:
            raise ServiceValidationError(f"Not a playable title: {media_id}")
        try:
            service = await self._data.service_for_title(mid.scope, mid.media_type, mid.tmdb_id)
        except ProviderError as err:
            raise HomeAssistantError(str(err)) from err
        try:
            await async_play_title(
                self.hass, self._tv, self._data, service, mid.media_type, mid.tmdb_id
            )
        except ProviderError as err:
            raise HomeAssistantError(str(err)) from err


def _folder(
    mid: MediaId,
    title: str,
    children: list[BrowseMedia] | None = None,
) -> BrowseMedia:
    children_class = MediaClass.DIRECTORY
    if mid.category:
        children_class = MediaClass.TV_SHOW if mid.media_type == TV else MediaClass.MOVIE
    return BrowseMedia(
        media_class=MediaClass.DIRECTORY,
        media_content_id=str(mid),
        media_content_type=MediaType.VIDEO,
        title=title,
        can_play=False,
        can_expand=True,
        children=children,
        children_media_class=children_class,
    )


def _search_title(query: str) -> str:
    return f"Suche: „{query}“"


def _title_item(scope: str, title: Title) -> BrowseMedia:
    return BrowseMedia(
        media_class=MediaClass.TV_SHOW if title.is_series else MediaClass.MOVIE,
        media_content_id=str(MediaId(scope, media_type=title.media_type, tmdb_id=title.tmdb_id)),
        media_content_type=MediaType.TVSHOW if title.is_series else MediaType.MOVIE,
        title=title.label,
        can_play=True,
        can_expand=False,
        thumbnail=title.poster_url(),
    )
