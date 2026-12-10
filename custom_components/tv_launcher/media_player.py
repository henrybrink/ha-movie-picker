"""One media player per TV: browse and search streaming catalogs, then start a title."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    BrowseError,
    BrowseMedia,
    MediaClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    SearchMedia,
    SearchMediaQuery,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from . import TvLauncherConfigEntry
from .api import Movie, TmdbError
from .api.tmdb import CATEGORIES
from .const import CONF_TV, SUBENTRY_TV
from .launcher import TvLauncherData, async_launch, tv_device_info
from .media_ids import MediaId, parse_media_id
from .providers import PROVIDERS, Provider, ProviderError

SEARCH = "search"

CATEGORY_TITLES = {
    "popular": "Beliebt",
    "new": "Neu",
    "top_rated": "Bestbewertet",
}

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
        self._tv_id = subentry.subentry_id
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

        query = self._data.queries.get(self._tv_id, "")
        if mid.provider is None:
            return _root(query)
        provider = _provider(mid.provider, BrowseError)
        if mid.category is None:
            return _provider_folder(provider, query)
        if mid.category == SEARCH:
            return await self._browse_search(provider, query, mid.page)
        if mid.category not in CATEGORIES:
            raise BrowseError(f"Unknown category: {mid.category}")
        try:
            page = await self._data.tmdb.discover(
                provider.tmdb_provider_id, mid.category, mid.page
            )
        except TmdbError as err:
            raise BrowseError(f"TMDB: {err}") from err

        children = [_movie_item(provider, m) for m in page.movies]
        if page.has_more:
            children.append(
                _folder(
                    MediaId(provider.key, mid.category, mid.page + 1),
                    "Mehr …",
                )
            )
        title = f"{provider.name}: {CATEGORY_TITLES[mid.category]}"
        if mid.page > 1:
            title += f" (Seite {mid.page})"
        return _folder(mid, title, children)

    async def _browse_search(self, provider: Provider, query: str, page: int) -> BrowseMedia:
        """Search results across the provider's whole catalog (server side, via TMDB)."""
        mid = MediaId(provider.key, SEARCH, page)
        if not query:
            return _folder(mid, f"{provider.name}: Suche (Suchfeld ist leer)", [])
        try:
            movies, next_page = await self._data.tmdb.search_on_provider(
                query, provider.tmdb_provider_id, start_page=page
            )
        except TmdbError as err:
            raise BrowseError(f"TMDB: {err}") from err
        children = [_movie_item(provider, m) for m in movies]
        if next_page is not None:
            children.append(_folder(MediaId(provider.key, SEARCH, next_page), "Mehr …"))
        return _folder(mid, f"{provider.name}: {_search_title(query)}", children)

    async def async_search_media(self, query: SearchMediaQuery) -> SearchMedia:
        scope: MediaId = MediaId()
        try:
            scope = parse_media_id(query.media_content_id)
        except ValueError:
            pass
        providers = (
            [_provider(scope.provider, BrowseError)]
            if scope.provider
            else list(PROVIDERS.values())
        )
        results: list[BrowseMedia] = []
        for provider in providers:
            try:
                movies, _ = await self._data.tmdb.search_on_provider(
                    query.search_query, provider.tmdb_provider_id
                )
            except TmdbError as err:
                raise HomeAssistantError(f"TMDB: {err}") from err
            results.extend(_movie_item(provider, m) for m in movies)
        return SearchMedia(result=results)

    # Playing ----------------------------------------------------------------

    async def async_play_media(
        self, media_type: MediaType | str, media_id: str, **kwargs: Any
    ) -> None:
        try:
            mid = parse_media_id(media_id)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        if not mid.is_movie or mid.provider is None:
            raise ServiceValidationError(f"Not a playable title: {media_id}")
        provider = _provider(mid.provider, ServiceValidationError)
        try:
            request = await self._data.request_for_movie(provider, mid.tmdb_id)
        except ProviderError as err:
            raise HomeAssistantError(str(err)) from err
        await async_launch(self.hass, self._tv, request)


def _provider(key: str, error: type[Exception]) -> Provider:
    try:
        return PROVIDERS[key]
    except KeyError as err:
        raise error(f"Unknown provider: {key}") from err


def _folder(
    mid: MediaId,
    title: str,
    children: list[BrowseMedia] | None = None,
    thumbnail: str | None = None,
) -> BrowseMedia:
    return BrowseMedia(
        media_class=MediaClass.DIRECTORY,
        media_content_id=str(mid),
        media_content_type=MediaType.VIDEO,
        title=title,
        can_play=False,
        can_expand=True,
        children=children,
        children_media_class=MediaClass.MOVIE if mid.category else MediaClass.DIRECTORY,
        thumbnail=thumbnail,
    )


def _search_title(query: str) -> str:
    return f"Suche: „{query}“"


def _root(query: str) -> BrowseMedia:
    children = [_folder(MediaId(p.key), p.name) for p in PROVIDERS.values()]
    if query:
        children = [
            _folder(MediaId(p.key, SEARCH), f"{p.name}: {_search_title(query)}")
            for p in PROVIDERS.values()
        ] + children
    return _folder(MediaId(), "TV Launcher", children)


def _provider_folder(provider: Provider, query: str) -> BrowseMedia:
    children = [
        _folder(MediaId(provider.key, category), title)
        for category, title in CATEGORY_TITLES.items()
    ]
    if query:
        children.insert(0, _folder(MediaId(provider.key, SEARCH), _search_title(query)))
    return _folder(MediaId(provider.key), provider.name, children)


def _movie_item(provider: Provider, movie: Movie) -> BrowseMedia:
    return BrowseMedia(
        media_class=MediaClass.MOVIE,
        media_content_id=str(MediaId(provider.key, tmdb_id=movie.tmdb_id)),
        media_content_type=MediaType.MOVIE,
        title=movie.label,
        can_play=True,
        can_expand=False,
        thumbnail=movie.poster_url(),
    )
