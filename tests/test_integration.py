"""Config flow, migration, browsing and playing inside a real Home Assistant test instance."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from homeassistant import config_entries
from homeassistant.components.media_player import (
    DOMAIN as MP_DOMAIN,
    BrowseMedia,
    SearchMediaQuery,
)
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.tv_launcher.api import Page, Title, TmdbAuthError, TmdbClient, WatchProvider
from custom_components.tv_launcher.const import (
    CONF_API_KEY,
    CONF_REGION,
    CONF_SERVICES,
    CONF_TV,
    DOMAIN,
    SUBENTRY_TV,
)
from custom_components.tv_launcher.launcher import match_source

TV = "media_player.wohnzimmer"
PLAYER = "media_player.tv_launcher_wohnzimmer"
INCEPTION = Title(27205, "Inception", "2010", "/p.jpg")
MATRIX = Title(603, "Matrix", "1999", None)
BREAKING_BAD = Title(1396, "Breaking Bad", "2008", "/b.jpg", "tv")

NETFLIX = {"id": 8, "name": "Netflix"}
DISNEY = {"id": 337, "name": "Disney Plus"}
HBO = {"id": 1899, "name": "HBO Max"}
REGION_PROVIDERS = [
    WatchProvider(8, "Netflix"),
    WatchProvider(337, "Disney Plus"),
    WatchProvider(1899, "HBO Max"),
]


@pytest.fixture
def tv(hass: HomeAssistant) -> str:
    entry = er.async_get(hass).async_get_or_create(
        MP_DOMAIN, "webostv", "tv-1", suggested_object_id="wohnzimmer"
    )
    hass.states.async_set(
        entry.entity_id,
        "on",
        {"friendly_name": "Wohnzimmer", "source_list": ["Live TV", "HDMI 1", "HBO Max", "Netflix"]},
    )
    return entry.entity_id


@pytest.fixture
def mock_validate():
    with patch(
        "custom_components.tv_launcher.config_flow.TmdbClient.validate", new_callable=AsyncMock
    ) as m:
        yield m


@pytest.fixture
def mock_providers():
    with patch(
        "custom_components.tv_launcher.config_flow.TmdbClient.watch_providers",
        new_callable=AsyncMock,
        return_value=REGION_PROVIDERS,
    ) as m:
        yield m


@pytest.fixture
def webos():
    with (
        patch("custom_components.tv_launcher.launcher._webos", new_callable=AsyncMock) as m,
        patch("custom_components.tv_launcher.launcher.CLOSE_DELAY", 0),
    ):
        yield m


async def _setup(
    hass: HomeAssistant, tv: str, services: list[dict] | None = None
) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=DOMAIN,
        data={CONF_API_KEY: "key", CONF_REGION: "DE"},
        options={CONF_SERVICES: services} if services else {},
        subentries_data=[
            ConfigSubentryData(
                data={CONF_TV: tv}, subentry_type=SUBENTRY_TV, title="Wohnzimmer", unique_id=tv
            )
        ],
    )
    entry.add_to_hass(hass)
    with patch("homeassistant.components.webostv.async_setup", return_value=True):
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _player(hass: HomeAssistant):
    return hass.data["entity_components"][MP_DOMAIN].get_entity(PLAYER)


async def _play(hass: HomeAssistant, media_id: str) -> None:
    await hass.services.async_call(
        MP_DOMAIN,
        "play_media",
        {"entity_id": PLAYER, "media_content_type": "video", "media_content_id": media_id},
        blocking=True,
    )


# Config ---------------------------------------------------------------------


async def test_user_flow_selects_services_and_adds_single_tv(
    hass, tv, mock_validate, mock_providers
):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "abc", CONF_REGION: "de"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "services"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SERVICES: []}
    )
    assert result["errors"] == {CONF_SERVICES: "no_services"}

    with patch("custom_components.tv_launcher.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_SERVICES: ["337", "8"]}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.data == {CONF_API_KEY: "abc", CONF_REGION: "DE"}
    assert entry.options == {CONF_SERVICES: [DISNEY, NETFLIX]}
    assert [s.data[CONF_TV] for s in entry.subentries.values()] == [tv]


async def test_user_flow_invalid_key(hass, tv, mock_validate):
    mock_validate.side_effect = TmdbAuthError
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "bad", CONF_REGION: "DE"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_options_flow_changes_services(hass, tv, webos, mock_providers):
    entry = await _setup(hass, tv)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SERVICES: ["8", "1899"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {CONF_SERVICES: [NETFLIX, HBO]}
    # The entry reloaded with the new services.
    assert [s.tmdb_id for s in entry.runtime_data.services] == [8, 1899]


async def test_subentry_flow_adds_second_tv(hass, tv, webos):
    second = er.async_get(hass).async_get_or_create(
        MP_DOMAIN, "webostv", "tv-2", suggested_object_id="schlafzimmer"
    ).entity_id
    hass.states.async_set(second, "off", {"friendly_name": "Schlafzimmer"})
    entry = await _setup(hass, tv)

    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_TV), context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_TV: second}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("media_player.tv_launcher_schlafzimmer").state == "off"

    # No free TV left.
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_TV), context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_tv"


async def test_migrate_v1_moves_tv_and_asks_for_key(hass, tv):
    entry = MockConfigEntry(domain=DOMAIN, version=1, unique_id=DOMAIN, data={CONF_TV: tv})
    entry.add_to_hass(hass)
    with patch("homeassistant.components.webostv.async_setup", return_value=True):
        await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.version == 2
    assert entry.state is config_entries.ConfigEntryState.SETUP_ERROR
    assert [s.data[CONF_TV] for s in entry.subentries.values()] == [tv]
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_entity_mirrors_tv_state(hass, tv, webos):
    await _setup(hass, tv)
    assert hass.states.get(PLAYER).state == "on"
    hass.states.async_set(tv, "off")
    await hass.async_block_till_done()
    assert hass.states.get(PLAYER).state == "off"


# Browsing and search ----------------------------------------------------------------


async def test_browse_single_service(hass, tv, webos):
    """Entries without options (v0.4) browse Netflix."""
    entry = await _setup(hass, tv)
    player = _player(hass)

    root = await player.async_browse_media()
    assert [c.media_content_id for c in root.children] == ["8"]

    folder = await player.async_browse_media(None, "8")
    assert [c.media_content_id for c in folder.children] == [
        "8/movie/popular/1",
        "8/movie/new/1",
        "8/movie/top_rated/1",
        "8/tv/popular/1",
        "8/tv/new/1",
        "8/tv/top_rated/1",
    ]

    discover = AsyncMock(return_value=Page([INCEPTION], page=1, total_pages=3))
    with patch.object(entry.runtime_data.tmdb, "discover", discover):
        page = await player.async_browse_media(None, "8/movie/popular/1")
    discover.assert_awaited_once_with([8], "movie", "popular", 1)
    assert [c.media_content_id for c in page.children] == [
        "8/movie/27205",
        "8/movie/popular/2",
    ]
    assert page.children[0].can_play and page.children[0].title == "Inception (2010)"


async def test_browse_series(hass, tv, webos):
    entry = await _setup(hass, tv)
    discover = AsyncMock(return_value=Page([BREAKING_BAD], page=1, total_pages=1))
    with patch.object(entry.runtime_data.tmdb, "discover", discover):
        page = await _player(hass).async_browse_media(None, "8/tv/new/1")
    discover.assert_awaited_once_with([8], "tv", "new", 1)
    item = page.children[0]
    assert item.media_content_id == "8/tv/1396"
    assert item.media_content_type == "tvshow" and item.can_play


async def test_browse_all_services_names_the_service(hass, tv, webos):
    entry = await _setup(hass, tv, [NETFLIX, DISNEY])
    player = _player(hass)

    root = await player.async_browse_media()
    assert [(c.media_content_id, c.title) for c in root.children] == [
        ("all", "Alle Dienste"),
        ("8", "Netflix"),
        ("337", "Disney Plus"),
    ]

    titles = [INCEPTION, MATRIX, Title(1, "Unknown", None, None)]
    discover = AsyncMock(return_value=Page(titles, page=1, total_pages=1))
    # Inception is on both (Netflix was picked first), Matrix only on Disney+,
    # the lookup for the third failed.
    providers = AsyncMock(return_value=[{337, 8}, {337, 2}, None])
    with (
        patch.object(entry.runtime_data.tmdb, "discover", discover),
        patch.object(entry.runtime_data.tmdb, "providers_for", providers),
    ):
        page = await player.async_browse_media(None, "all/movie/popular/1")
    discover.assert_awaited_once_with([8, 337], "movie", "popular", 1)
    assert [c.media_content_id for c in page.children] == [
        "8/movie/27205",
        "337/movie/603",
        "all/movie/1",
    ]


async def test_browse_rejects_unselected_service(hass, tv, webos):
    await _setup(hass, tv)
    from homeassistant.components.media_player import BrowseError

    with pytest.raises(BrowseError):
        await _player(hass).async_browse_media(None, "337/movie/popular/1")


async def test_search(hass, tv, webos):
    entry = await _setup(hass, tv)
    search = AsyncMock(return_value=([(INCEPTION, {8}), (BREAKING_BAD, {8})], None))
    with patch.object(entry.runtime_data.tmdb, "search_on_providers", search):
        result = await _player(hass).async_search_media(SearchMediaQuery(search_query="incep"))
    search.assert_awaited_once_with("incep", [8])
    assert isinstance(result.result[0], BrowseMedia)
    assert [r.media_content_id for r in result.result] == ["8/movie/27205", "8/tv/1396"]


async def test_search_folder_from_media_id(hass, tv, webos):
    entry = await _setup(hass, tv, [NETFLIX, DISNEY])
    search = AsyncMock(return_value=([(INCEPTION, {337})], 4))
    with patch.object(entry.runtime_data.tmdb, "search_on_providers", search):
        results = await _player(hass).async_browse_media("video", "all/search/1/die%20welle")
    search.assert_awaited_once_with("die welle", [8, 337], start_page=1)
    assert [c.media_content_id for c in results.children] == [
        "337/movie/27205",
        "all/search/4/die%20welle",
    ]


async def test_search_on_providers_scans_pages(hass):
    client = TmdbClient(None, "key")
    pages = {
        1: Page([Title(i, f"M{i}", None, None) for i in range(1, 21)], 1, 5),
        2: Page([Title(i, f"M{i}", None, None) for i in range(21, 41)], 2, 5),
        3: Page([Title(i, f"M{i}", None, None) for i in range(41, 61)], 3, 5),
    }

    async def search(query, page=1):
        return pages[page]

    async def providers(media_type, tmdb_id):
        # Every 5th title is on Netflix (8), every 7th on Disney+ (337).
        found = {2}
        if tmdb_id % 5 == 0:
            found.add(8)
        if tmdb_id % 7 == 0:
            found.add(337)
        return found

    with (
        patch.object(client, "search", side_effect=search),
        patch.object(client, "streaming_provider_ids", side_effect=providers),
    ):
        matches, next_page = await client.search_on_providers("m", [8])
    assert [t.tmdb_id for t, _ in matches] == [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]
    assert next_page == 4

    with (
        patch.object(client, "search", side_effect=search),
        patch.object(client, "streaming_provider_ids", side_effect=providers),
    ):
        matches, next_page = await client.search_on_providers("m", [8, 337], min_results=4)
    assert [(t.tmdb_id, hit) for t, hit in matches] == [
        (5, {8}), (7, {337}), (10, {8}), (14, {337}), (15, {8}), (20, {8}),
    ]
    assert next_page == 2


# Playing --------------------------------------------------------------------------


async def test_play_uses_wikidata_id_and_caches(hass, tv, webos):
    entry = await _setup(hass, tv)
    lookup = AsyncMock(return_value={27205: "70131314"})
    with patch.object(entry.runtime_data.wikidata, "provider_ids", lookup):
        # v0.4 id and the current one resolve to the same cache entry.
        await _play(hass, "netflix/movie/27205")
        await _play(hass, "8/movie/27205")
    lookup.assert_awaited_once_with("P1874", [27205], "movie")
    webos.assert_any_await(
        hass,
        tv,
        "system.launcher/launch",
        {
            "id": "netflix",
            "contentId": "m=http://api.netflix.com/catalog/titles/movies/70131314&source_type=4",
        },
    )


async def test_play_series_on_netflix(hass, tv, webos):
    entry = await _setup(hass, tv)
    lookup = AsyncMock(return_value={1396: "70143836"})
    with patch.object(entry.runtime_data.wikidata, "provider_ids", lookup):
        await _play(hass, "8/tv/1396")
    lookup.assert_awaited_once_with("P1874", [1396], "tv")
    assert entry.runtime_data.ids["netflix"] == {"tv/1396": "70143836"}
    webos.assert_any_await(
        hass,
        tv,
        "system.launcher/launch",
        {
            "id": "netflix",
            "contentId": "m=http://api.netflix.com/catalog/titles/movies/70143836&source_type=4",
        },
    )


async def test_play_falls_back_to_search(hass, tv, webos):
    entry = await _setup(hass, tv)
    with (
        patch.object(entry.runtime_data.wikidata, "provider_ids", AsyncMock(return_value={})),
        patch.object(entry.runtime_data.tmdb, "title", AsyncMock(return_value=INCEPTION)),
    ):
        await _play(hass, "8/movie/27205")
    webos.assert_any_await(
        hass,
        tv,
        "system.launcher/launch",
        {"id": "netflix", "contentId": "m=https://www.netflix.com/search?q=Inception&source_type=4"},
    )


async def test_play_known_app_opens_it(hass, tv, webos):
    await _setup(hass, tv, [NETFLIX, DISNEY])
    await _play(hass, "337/movie/603")
    # Just opening an app does not close it first.
    assert [c.args[2] for c in webos.await_args_list] == ["system.launcher/launch"]
    webos.assert_awaited_with(
        hass, tv, "system.launcher/launch", {"id": "com.disney.disneyplus-prod"}
    )


async def test_play_unknown_app_uses_tv_source(hass, tv, webos):
    await _setup(hass, tv, [HBO])
    calls = async_mock_service(hass, MP_DOMAIN, "select_source")
    await _play(hass, "1899/tv/1396")
    assert [c.data for c in calls] == [{"entity_id": tv, "source": "HBO Max"}]
    webos.assert_not_awaited()


async def test_play_all_scope_picks_first_selected_service(hass, tv, webos):
    entry = await _setup(hass, tv, [DISNEY, NETFLIX])
    lookup = AsyncMock(return_value={8, 337})
    with patch.object(entry.runtime_data.tmdb, "streaming_provider_ids", lookup):
        await _play(hass, "all/movie/603")
    lookup.assert_awaited_once_with("movie", 603)
    webos.assert_awaited_with(
        hass, tv, "system.launcher/launch", {"id": "com.disney.disneyplus-prod"}
    )


async def test_play_all_scope_not_on_selected_service(hass, tv, webos):
    entry = await _setup(hass, tv, [DISNEY, NETFLIX])
    with (
        patch.object(
            entry.runtime_data.tmdb, "streaming_provider_ids", AsyncMock(return_value={2})
        ),
        pytest.raises(HomeAssistantError),
    ):
        await _play(hass, "all/movie/603")


async def test_play_action_still_works(hass, tv, webos):
    await _setup(hass, tv)
    await hass.services.async_call(
        DOMAIN, "play", {"provider": "netflix", "content": "80189685"}, blocking=True
    )
    webos.assert_any_await(
        hass,
        tv,
        "system.launcher/launch",
        {
            "id": "netflix",
            "contentId": "m=http://api.netflix.com/catalog/titles/movies/80189685&source_type=4",
        },
    )


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("HBO Max", "HBO Max"),
        ("Disney Plus", "Disney+"),
        ("Amazon Prime Video", "Prime Video"),
        ("Paramount Plus", "Paramount+"),
        ("WOW", None),
        ("TV", None),
    ],
)
def test_match_source(name, expected):
    sources = ["Live TV", "HDMI 1", "HBO Max", "Disney+", "Prime Video", "Paramount+"]
    assert match_source(sources, name) == expected


# Details page ------------------------------------------------------------------------


async def test_ws_details_lists_streaming_services(hass, tv, webos, hass_ws_client):
    entry = await _setup(hass, tv, [NETFLIX, DISNEY, HBO])
    tmdb = entry.runtime_data.tmdb
    client = await hass_ws_client(hass)
    with (
        patch.object(tmdb, "details", AsyncMock(return_value={"title": "Breaking Bad"})),
        patch.object(tmdb, "streaming_provider_ids", AsyncMock(return_value={1899, 8, 2})),
    ):
        await client.send_json_auto_id(
            {"type": "tv_launcher/details", "media_type": "tv", "tmdb_id": 1396}
        )
        msg = await client.receive_json()
    assert msg["success"]
    assert msg["result"] == {
        "title": "Breaking Bad",
        # In the user's order, only services that stream it.
        "services": [{"key": "8", "name": "Netflix"}, {"key": "1899", "name": "HBO Max"}],
        "services_known": True,
    }


async def test_ws_details_offers_all_services_if_lookup_fails(hass, tv, webos, hass_ws_client):
    from custom_components.tv_launcher.api import TmdbError

    entry = await _setup(hass, tv, [NETFLIX, DISNEY])
    tmdb = entry.runtime_data.tmdb
    client = await hass_ws_client(hass)
    with (
        patch.object(tmdb, "details", AsyncMock(return_value={"title": "X"})),
        patch.object(tmdb, "streaming_provider_ids", AsyncMock(side_effect=TmdbError("down"))),
    ):
        await client.send_json_auto_id(
            {"type": "tv_launcher/details", "media_type": "movie", "tmdb_id": 1}
        )
        msg = await client.receive_json()
    assert [s["key"] for s in msg["result"]["services"]] == ["8", "337"]
    assert msg["result"]["services_known"] is False


async def test_ws_details_tmdb_error(hass, tv, webos, hass_ws_client):
    from custom_components.tv_launcher.api import TmdbError

    entry = await _setup(hass, tv)
    client = await hass_ws_client(hass)
    with patch.object(
        entry.runtime_data.tmdb, "details", AsyncMock(side_effect=TmdbError("down"))
    ):
        await client.send_json_auto_id(
            {"type": "tv_launcher/details", "media_type": "movie", "tmdb_id": 1}
        )
        msg = await client.receive_json()
    assert not msg["success"] and msg["error"]["code"] == "tmdb_error"


async def test_ws_season(hass, tv, webos, hass_ws_client):
    entry = await _setup(hass, tv)
    season = {"number": 2, "name": "Staffel 2", "episodes": []}
    lookup = AsyncMock(return_value=season)
    client = await hass_ws_client(hass)
    with patch.object(entry.runtime_data.tmdb, "season", lookup):
        await client.send_json_auto_id(
            {"type": "tv_launcher/season", "tmdb_id": 1396, "season_number": 2}
        )
        msg = await client.receive_json()
    lookup.assert_awaited_once_with(1396, 2)
    assert msg["success"] and msg["result"] == season


# Misc --------------------------------------------------------------------------------


async def test_diagnostics_redacts_key(hass, tv, webos):
    from custom_components.tv_launcher.diagnostics import async_get_config_entry_diagnostics

    entry = await _setup(hass, tv, [NETFLIX])
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["data"][CONF_API_KEY] == "**REDACTED**"
    assert diag["options"] == {CONF_SERVICES: [NETFLIX]}


async def test_frontend_is_served_and_registered(hass, tv, webos, hass_client):
    await _setup(hass, tv)
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

    urls = list(hass.data[DATA_EXTRA_MODULE_URL].urls)
    assert any(u.startswith("/tv_launcher/tv-launcher.js?v=") for u in urls)
    client = await hass_client()
    resp = await client.get("/tv_launcher/tv-launcher.js")
    assert resp.status == 200
    text = await resp.text()
    assert 'customElements.define("tv-launcher-dialog"' in text
    assert 'window.addEventListener("hass-more-info"' in text


async def test_old_search_field_entity_is_removed(hass, tv, webos):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=DOMAIN,
        data={CONF_API_KEY: "key", CONF_REGION: "DE"},
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "text", DOMAIN, "sub_search", config_entry=entry, suggested_object_id="old_search"
    )
    with patch("homeassistant.components.webostv.async_setup", return_value=True):
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(old.entity_id) is None
