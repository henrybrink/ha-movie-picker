"""Config flow, migration, browsing and playing inside a real Home Assistant test instance."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.components.media_player import (
    DOMAIN as MP_DOMAIN,
    BrowseMedia,
    SearchMediaQuery,
)
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er

from custom_components.tv_launcher.api import Movie, TmdbAuthError
from custom_components.tv_launcher.api.tmdb import Page
from custom_components.tv_launcher.const import (
    CONF_API_KEY,
    CONF_REGION,
    CONF_TV,
    DOMAIN,
    SUBENTRY_TV,
)

TV = "media_player.wohnzimmer"
INCEPTION = Movie(27205, "Inception", "2010", "/p.jpg")


@pytest.fixture
def tv(hass: HomeAssistant) -> str:
    entry = er.async_get(hass).async_get_or_create(
        MP_DOMAIN, "webostv", "tv-1", suggested_object_id="wohnzimmer"
    )
    hass.states.async_set(entry.entity_id, "on", {"friendly_name": "Wohnzimmer"})
    return entry.entity_id


@pytest.fixture
def mock_validate():
    with patch(
        "custom_components.tv_launcher.config_flow.TmdbClient.validate", new_callable=AsyncMock
    ) as m:
        yield m


@pytest.fixture
def webos():
    with (
        patch("custom_components.tv_launcher.launcher._webos", new_callable=AsyncMock) as m,
        patch("custom_components.tv_launcher.launcher.CLOSE_DELAY", 0),
    ):
        yield m


async def _setup(hass: HomeAssistant, tv: str) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=DOMAIN,
        data={CONF_API_KEY: "key", CONF_REGION: "DE"},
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


def _player(hass: HomeAssistant, entry: MockConfigEntry):
    return hass.data["entity_components"][MP_DOMAIN].get_entity(
        "media_player.tv_launcher_wohnzimmer"
    )


async def test_user_flow_adds_single_tv(hass, tv, mock_validate):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    with patch("custom_components.tv_launcher.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_API_KEY: "abc", CONF_REGION: "de"}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.data == {CONF_API_KEY: "abc", CONF_REGION: "DE"}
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
    state = hass.states.get("media_player.tv_launcher_wohnzimmer")
    assert state.state == "on"
    hass.states.async_set(tv, "off")
    await hass.async_block_till_done()
    assert hass.states.get("media_player.tv_launcher_wohnzimmer").state == "off"


async def test_browse(hass, tv, webos):
    entry = await _setup(hass, tv)
    player = _player(hass, entry)

    root = await player.async_browse_media()
    assert [c.media_content_id for c in root.children] == ["netflix"]

    folder = await player.async_browse_media(None, "netflix")
    assert [c.media_content_id for c in folder.children] == [
        "netflix/popular/1",
        "netflix/new/1",
        "netflix/top_rated/1",
    ]

    discover = AsyncMock(return_value=Page([INCEPTION], page=1, total_pages=3))
    with patch.object(entry.runtime_data.tmdb, "discover", discover):
        page = await player.async_browse_media(None, "netflix/popular/1")
    discover.assert_awaited_once_with(8, "popular", 1)
    assert [c.media_content_id for c in page.children] == [
        "netflix/movie/27205",
        "netflix/popular/2",
    ]
    assert page.children[0].can_play and page.children[0].title == "Inception (2010)"


async def test_search(hass, tv, webos):
    entry = await _setup(hass, tv)
    player = _player(hass, entry)
    search = AsyncMock(return_value=([INCEPTION], None))
    with patch.object(entry.runtime_data.tmdb, "search_on_provider", search):
        result = await player.async_search_media(SearchMediaQuery(search_query="incep"))
    search.assert_awaited_once_with("incep", 8)
    assert isinstance(result.result[0], BrowseMedia)
    assert result.result[0].media_content_id == "netflix/movie/27205"


async def test_play_uses_wikidata_id_and_caches(hass, tv, webos):
    entry = await _setup(hass, tv)
    lookup = AsyncMock(return_value={27205: "70131314"})
    with patch.object(entry.runtime_data.wikidata, "provider_ids", lookup):
        for _ in range(2):
            await hass.services.async_call(
                MP_DOMAIN,
                "play_media",
                {
                    "entity_id": "media_player.tv_launcher_wohnzimmer",
                    "media_content_type": "movie",
                    "media_content_id": "netflix/movie/27205",
                },
                blocking=True,
            )
    lookup.assert_awaited_once_with("P1874", [27205])
    webos.assert_any_await(
        hass,
        tv,
        "system.launcher/launch",
        {
            "id": "netflix",
            "contentId": "m=http://api.netflix.com/catalog/titles/movies/70131314&source_type=4",
        },
    )


async def test_play_falls_back_to_search(hass, tv, webos):
    entry = await _setup(hass, tv)
    with (
        patch.object(entry.runtime_data.wikidata, "provider_ids", AsyncMock(return_value={})),
        patch.object(entry.runtime_data.tmdb, "movie", AsyncMock(return_value=INCEPTION)),
    ):
        await hass.services.async_call(
            MP_DOMAIN,
            "play_media",
            {
                "entity_id": "media_player.tv_launcher_wohnzimmer",
                "media_content_type": "movie",
                "media_content_id": "netflix/movie/27205",
            },
            blocking=True,
        )
    webos.assert_any_await(
        hass,
        tv,
        "system.launcher/launch",
        {"id": "netflix", "contentId": "m=https://www.netflix.com/search?q=Inception&source_type=4"},
    )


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


async def test_diagnostics_redacts_key(hass, tv, webos):
    from custom_components.tv_launcher.diagnostics import async_get_config_entry_diagnostics

    entry = await _setup(hass, tv)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["data"][CONF_API_KEY] == "**REDACTED**"




async def test_search_folder_from_media_id(hass, tv, webos):
    entry = await _setup(hass, tv)
    player = _player(hass, entry)
    search = AsyncMock(return_value=([INCEPTION], 4))
    with patch.object(entry.runtime_data.tmdb, "search_on_provider", search):
        results = await player.async_browse_media("video", "netflix/search/1/die%20welle")
    search.assert_awaited_once_with("die welle", 8, start_page=1)
    assert [c.media_content_id for c in results.children] == [
        "netflix/movie/27205",
        "netflix/search/4/die%20welle",
    ]


async def test_card_is_served_and_registered(hass, tv, webos, hass_client):
    await _setup(hass, tv)
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

    urls = list(hass.data[DATA_EXTRA_MODULE_URL].urls)
    assert any(u.startswith("/tv_launcher/tv-launcher-card.js?v=") for u in urls)
    client = await hass_client()
    resp = await client.get("/tv_launcher/tv-launcher-card.js")
    assert resp.status == 200
    assert "customElements.define(\"tv-launcher-card\"" in await resp.text()


async def test_search_on_provider_scans_pages(hass):
    from custom_components.tv_launcher.api import TmdbClient

    client = TmdbClient(None, "key")
    pages = {
        1: Page([Movie(i, f"M{i}", None, None) for i in range(1, 21)], 1, 5),
        2: Page([Movie(i, f"M{i}", None, None) for i in range(21, 41)], 2, 5),
        3: Page([Movie(i, f"M{i}", None, None) for i in range(41, 61)], 3, 5),
    }

    async def search(query, page=1):
        return pages[page]

    async def providers(tmdb_id):
        # Every 5th title is on Netflix (provider 8).
        return {8} if tmdb_id % 5 == 0 else {337}

    with (
        patch.object(client, "search", side_effect=search),
        patch.object(client, "streaming_provider_ids", side_effect=providers),
    ):
        movies, next_page = await client.search_on_provider("m", 8)
    assert [m.tmdb_id for m in movies] == [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]
    assert next_page == 4

    with (
        patch.object(client, "search", side_effect=search),
        patch.object(client, "streaming_provider_ids", side_effect=providers),
    ):
        movies, next_page = await client.search_on_provider("m", 8, min_results=4)
    assert [m.tmdb_id for m in movies] == [5, 10, 15, 20]
    assert next_page == 2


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
