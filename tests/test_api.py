"""Pure tests for the TMDB/Wikidata helpers and media ids."""

from unittest.mock import AsyncMock, patch

import pytest

from custom_components.tv_launcher.api.tmdb import (
    Title,
    TmdbClient,
    TmdbError,
    WatchProvider,
    details_from_api,
    season_from_api,
    tmdb_language,
)
from custom_components.tv_launcher.api.wikidata import build_query, parse_result
from custom_components.tv_launcher.media_ids import MediaId, parse_media_id


def test_wikidata_query():
    q = build_query("P1874", [27205, 603])
    assert 'VALUES ?tmdb { "27205" "603" }' in q
    assert "wdt:P4947 ?tmdb ; wdt:P1874 ?pid" in q


def test_wikidata_query_for_series():
    assert "wdt:P4983 ?tmdb ; wdt:P1874 ?pid" in build_query("P1874", [1396], "tv")


def test_wikidata_query_rejects_bad_property():
    with pytest.raises(ValueError):
        build_query("P1874 } DROP", [1])


def test_wikidata_parse_keeps_first_id():
    data = {"results": {"bindings": [
        {"tmdb": {"value": "27205"}, "pid": {"value": "70131314"}},
        {"tmdb": {"value": "27205"}, "pid": {"value": "99999999"}},
        {"tmdb": {"value": "603"}, "pid": {"value": "20557937"}},
        {"tmdb": {"value": "x"}, "pid": {"value": "1"}},
    ]}}
    assert parse_result(data) == {27205: "70131314", 603: "20557937"}


def test_tmdb_auth_modes():
    assert TmdbClient(None, "abc123")._auth() == ({}, {"api_key": "abc123"})
    headers, params = TmdbClient(None, "eyJhbGciOi.x.y")._auth()
    assert headers == {"Authorization": "Bearer eyJhbGciOi.x.y"} and params == {}


def test_tmdb_language():
    assert tmdb_language("de", "DE") == "de-DE"
    assert tmdb_language("en-GB", "DE") == "en-GB"
    assert tmdb_language(None, "AT") == "en-AT"


def test_title_from_api():
    m = Title.from_api({"id": 27205, "title": "Inception", "release_date": "2010-07-15",
                        "poster_path": "/p.jpg"})
    assert m.label == "Inception (2010)" and not m.is_series
    assert m.poster_url() == "https://image.tmdb.org/t/p/w342/p.jpg"
    assert Title.from_api({"id": 1, "title": "X", "release_date": ""}).label == "X"

    s = Title.from_api({"id": 1396, "name": "Breaking Bad", "first_air_date": "2008-01-20"}, "tv")
    assert s.label == "Breaking Bad (2008)" and s.is_series and s.media_type == "tv"


async def test_search_keeps_movies_and_series():
    client = TmdbClient(None, "key")
    data = {"page": 1, "total_pages": 1, "results": [
        {"media_type": "movie", "id": 1, "title": "M"},
        {"media_type": "person", "id": 2, "name": "P"},
        {"media_type": "tv", "id": 3, "name": "S"},
    ]}
    with patch.object(client, "_get", AsyncMock(return_value=data)) as get:
        page = await client.search("x")
    assert get.await_args.args[0] == "/search/multi"
    assert [(t.tmdb_id, t.media_type) for t in page.titles] == [(1, "movie"), (3, "tv")]


async def test_discover_ors_providers():
    client = TmdbClient(None, "key")
    data = {"page": 1, "total_pages": 1, "results": [{"id": 3, "name": "S"}]}
    with patch.object(client, "_get", AsyncMock(return_value=data)) as get:
        page = await client.discover([337, 8], "tv", "new")
    path, params = get.await_args.args
    assert path == "/discover/tv"
    assert params["with_watch_providers"] == "8|337"
    assert params["sort_by"] == "first_air_date.desc" and "first_air_date.lte" in params
    assert page.titles[0].is_series


async def test_watch_providers_merges_and_sorts():
    client = TmdbClient(None, "key", region="DE")
    movie = {"results": [
        {"provider_id": 337, "provider_name": "Disney Plus", "display_priorities": {"DE": 3}},
        {"provider_id": 8, "provider_name": "Netflix", "display_priorities": {"DE": 0}},
    ]}
    tv = {"results": [
        {"provider_id": 8, "provider_name": "Netflix", "display_priorities": {"DE": 0}},
        {"provider_id": 1899, "provider_name": "HBO Max", "display_priorities": {"DE": 5}},
    ]}

    async def get(path, params=None):
        return movie if path.endswith("/movie") else tv

    with patch.object(client, "_get", side_effect=get):
        providers = await client.watch_providers()
    assert providers == [
        WatchProvider(8, "Netflix"),
        WatchProvider(337, "Disney Plus"),
        WatchProvider(1899, "HBO Max"),
    ]


def test_movie_details():
    d = details_from_api({
        "id": 27205, "title": "Inception", "release_date": "2010-07-15", "runtime": 148,
        "overview": "Dreams.", "tagline": "Your mind is the scene of the crime.",
        "genres": [{"id": 1, "name": "Action"}, {"id": 2, "name": "Science Fiction"}],
        "vote_average": 8.369, "vote_count": 37000, "poster_path": "/p.jpg", "backdrop_path": "/b.jpg",
    }, "movie")
    assert d["title"] == "Inception" and d["year"] == "2010" and d["runtime"] == 148
    assert d["genres"] == ["Action", "Science Fiction"] and d["rating"] == 8.4
    assert d["backdrop"] == "https://image.tmdb.org/t/p/w780/b.jpg"
    assert "seasons" not in d


def test_series_details_sorts_seasons_and_skips_rare_ratings():
    d = details_from_api({
        "id": 1396, "name": "Breaking Bad", "first_air_date": "2008-01-20",
        "episode_run_time": [47], "number_of_seasons": 2, "number_of_episodes": 14,
        "vote_average": 9.0, "vote_count": 3, "seasons": [
            {"season_number": 0, "name": "Specials", "episode_count": 9, "air_date": "2009-02-17"},
            {"season_number": 2, "name": "Staffel 2", "episode_count": 13, "air_date": "2009-03-08"},
            {"season_number": 1, "name": "Staffel 1", "episode_count": 7, "air_date": None},
            {"season_number": 3, "name": "Staffel 3", "episode_count": 0},
        ],
    }, "tv")
    assert d["rating"] is None and d["runtime"] == 47 and d["overview"] == ""
    assert [(s["number"], s["year"]) for s in d["seasons"]] == [(1, None), (2, "2009"), (0, "2009")]


def test_season_from_api():
    s = season_from_api({"season_number": 1, "name": "Staffel 1", "episodes": [
        {"episode_number": 1, "name": "Pilot", "overview": "", "still_path": "/s.jpg",
         "air_date": "2008-01-20", "runtime": 58},
    ]})
    assert s["episodes"] == [{
        "number": 1, "name": "Pilot", "overview": "", "still": "https://image.tmdb.org/t/p/w300/s.jpg",
        "air_date": "2008-01-20", "runtime": 58,
    }]


async def test_missing_german_overviews_are_filled_in_english():
    client = TmdbClient(None, "key", language="de-DE")
    german = {"season_number": 1, "episodes": [
        {"episode_number": 1, "name": "Der Einstieg", "overview": "Deutsch."},
        {"episode_number": 2, "name": "Folge 2", "overview": ""},
    ]}
    english = {"season_number": 1, "episodes": [
        {"episode_number": 1, "name": "Pilot", "overview": "English 1."},
        {"episode_number": 2, "name": "Cat's in the Bag", "overview": "English 2."},
    ]}

    async def get(path, params=None):
        return english if params["language"] == "en-US" else german

    with patch.object(client, "_get", side_effect=get):
        season = await client.season(1396, 1)
    assert [(e["name"], e["overview"]) for e in season["episodes"]] == [
        ("Der Einstieg", "Deutsch."), ("Folge 2", "English 2."),
    ]

    # A failing English request leaves the gaps instead of failing the page.
    async def get_fail(path, params=None):
        if params["language"] == "en-US":
            raise TmdbError("down")
        return {"id": 1, "title": "X", "overview": ""}

    with patch.object(client, "_get", side_effect=get_fail):
        assert (await client.details("movie", 1))["overview"] == ""


@pytest.mark.parametrize("mid", [
    MediaId(),
    MediaId("8"),
    MediaId("all"),
    MediaId("8", media_type="movie", category="popular", page=3),
    MediaId("all", media_type="tv", category="new", page=1),
    MediaId("8", media_type="movie", tmdb_id=27205),
    MediaId("all", media_type="tv", tmdb_id=1396),
    MediaId("netflix", media_type="movie", tmdb_id=27205),
    MediaId("all", category="search", page=2, query="Die Welle / 2008"),
])
def test_media_id_roundtrip(mid):
    assert parse_media_id(str(mid)) == mid


def test_media_id_category_defaults_to_page_one():
    assert parse_media_id("8/tv/popular") == MediaId("8", media_type="tv", category="popular")


@pytest.mark.parametrize("value", [
    "8/movie/abc/x", "a/b/c/d", "8/movie/popular/0", "8/search/1/%20", "8/search",
    "8/person/1", "8/movie/1/2", "/movie/1",
])
def test_media_id_invalid(value):
    with pytest.raises(ValueError):
        parse_media_id(value)
