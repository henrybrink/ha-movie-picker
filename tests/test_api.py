"""Pure tests for the TMDB/Wikidata helpers and media ids."""

import pytest

from custom_components.tv_launcher.api.tmdb import Movie, TmdbClient
from custom_components.tv_launcher.api.wikidata import build_query, parse_result
from custom_components.tv_launcher.media_ids import MediaId, parse_media_id


def test_wikidata_query():
    q = build_query("P1874", [27205, 603])
    assert 'VALUES ?tmdb { "27205" "603" }' in q
    assert "wdt:P4947 ?tmdb ; wdt:P1874 ?pid" in q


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


def test_movie_from_api():
    m = Movie.from_api({"id": 27205, "title": "Inception", "release_date": "2010-07-15",
                        "poster_path": "/p.jpg"})
    assert m.label == "Inception (2010)"
    assert m.poster_url() == "https://image.tmdb.org/t/p/w342/p.jpg"
    assert Movie.from_api({"id": 1, "title": "X", "release_date": ""}).label == "X"


@pytest.mark.parametrize("mid", [
    MediaId(),
    MediaId("netflix"),
    MediaId("netflix", "popular", 3),
    MediaId("netflix", tmdb_id=27205),
    MediaId("netflix", "search", 2, query="Die Welle / 2008"),
])
def test_media_id_roundtrip(mid):
    assert parse_media_id(str(mid)) == mid


@pytest.mark.parametrize("value", [
    "netflix/movie/abc", "a/b/c/d", "netflix/popular/0", "netflix/search/1/%20", "netflix/search",
])
def test_media_id_invalid(value):
    with pytest.raises(ValueError):
        parse_media_id(value)
