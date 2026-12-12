"""Minimal TMDB client: browse streaming catalogs (movies and series) and search titles.

Data about which provider streams a title comes from JustWatch via TMDB and must be
attributed to JustWatch. Each user brings their own TMDB API key.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

import aiohttp

API_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p/"
TIMEOUT = aiohttp.ClientTimeout(total=15)

MOVIE = "movie"
TV = "tv"
MEDIA_TYPES = (MOVIE, TV)

# Category key -> discover parameters, per media type.
CATEGORIES: dict[str, dict[str, dict[str, str]]] = {
    MOVIE: {
        "popular": {"sort_by": "popularity.desc"},
        "new": {"sort_by": "primary_release_date.desc", "vote_count.gte": "20"},
        "top_rated": {"sort_by": "vote_average.desc", "vote_count.gte": "500"},
    },
    TV: {
        "popular": {"sort_by": "popularity.desc"},
        "new": {"sort_by": "first_air_date.desc", "vote_count.gte": "20"},
        "top_rated": {"sort_by": "vote_average.desc", "vote_count.gte": "300"},
    },
}
CATEGORY_KEYS = tuple(CATEGORIES[MOVIE])
# "New" must not list titles that are announced but not out yet.
_RELEASE_FIELD = {MOVIE: "primary_release_date.lte", TV: "first_air_date.lte"}


class TmdbError(Exception):
    """TMDB request failed."""


class TmdbAuthError(TmdbError):
    """The API key was rejected."""


def tmdb_language(ha_language: str | None, region: str) -> str:
    """TMDB language tag from Home Assistant's language, e.g. "de" + "DE" -> "de-DE"."""
    lang = ha_language or "en"
    return lang if "-" in lang else f"{lang}-{region}"


@dataclass(frozen=True)
class Title:
    """A movie or a series."""

    tmdb_id: int
    title: str
    year: str | None
    poster_path: str | None
    media_type: str = MOVIE

    @property
    def is_series(self) -> bool:
        return self.media_type == TV

    @property
    def label(self) -> str:
        return f"{self.title} ({self.year})" if self.year else self.title

    def poster_url(self, size: str = "w342") -> str | None:
        return f"{IMAGE_URL}{size}{self.poster_path}" if self.poster_path else None

    @classmethod
    def from_api(cls, data: dict[str, Any], media_type: str = MOVIE) -> Title:
        if media_type == TV:
            name = data.get("name") or data.get("original_name")
            day = data.get("first_air_date") or ""
        else:
            name = data.get("title") or data.get("original_title")
            day = data.get("release_date") or ""
        return cls(
            tmdb_id=int(data["id"]),
            title=name or str(data["id"]),
            year=day[:4] or None,
            poster_path=data.get("poster_path"),
            media_type=media_type,
        )


@dataclass(frozen=True)
class Page:
    titles: list[Title]
    page: int
    total_pages: int

    @property
    def has_more(self) -> bool:
        return self.page < self.total_pages


@dataclass(frozen=True)
class WatchProvider:
    tmdb_id: int
    name: str


class TmdbClient:
    """Accepts a v3 API key or a v4 read access token."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        language: str = "de-DE",
        region: str = "DE",
    ) -> None:
        self._session = session
        self._api_key = api_key.strip()
        self.language = language
        self.region = region.upper()
        # (media type, TMDB id) -> provider ids streaming it in the region (per session).
        self._providers: dict[tuple[str, int], set[int]] = {}
        self._limit = asyncio.Semaphore(8)

    def _auth(self) -> tuple[dict[str, str], dict[str, str]]:
        # v4 read access tokens are JWTs; v3 keys are 32 hex characters.
        if self._api_key.startswith("eyJ"):
            return {"Authorization": f"Bearer {self._api_key}"}, {}
        return {}, {"api_key": self._api_key}

    async def _get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        headers, auth_params = self._auth()
        query = {**auth_params, **(params or {})}
        try:
            async with self._session.get(
                f"{API_URL}{path}", params=query, headers=headers, timeout=TIMEOUT
            ) as resp:
                if resp.status == 401:
                    raise TmdbAuthError("TMDB rejected the API key")
                if resp.status >= 400:
                    raise TmdbError(f"TMDB returned HTTP {resp.status} for {path}")
                return await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise TmdbError(f"TMDB request failed: {err}") from err

    async def validate(self) -> None:
        """Raise TmdbAuthError if the key is invalid."""
        await self._get("/authentication")

    async def watch_providers(self) -> list[WatchProvider]:
        """Streaming services TMDB knows in the region (movies and series), most relevant first."""
        params = {"language": self.language, "watch_region": self.region}
        movie, tv = await asyncio.gather(
            self._get("/watch/providers/movie", params),
            self._get("/watch/providers/tv", params),
        )
        found: dict[int, tuple[int, str]] = {}
        for item in (movie.get("results") or []) + (tv.get("results") or []):
            pid = int(item["provider_id"])
            priority = (item.get("display_priorities") or {}).get(
                self.region, item.get("display_priority", 999)
            )
            name = item.get("provider_name") or str(pid)
            if pid not in found or priority < found[pid][0]:
                found[pid] = (priority, name)
        ordered = sorted(found.items(), key=lambda kv: (kv[1][0], kv[1][1].lower()))
        return [WatchProvider(pid, name) for pid, (_, name) in ordered]

    async def discover(
        self, provider_ids: Iterable[int], media_type: str, category: str, page: int = 1
    ) -> Page:
        """Titles streamable (flatrate) on any of the providers in the configured region."""
        params = {
            "language": self.language,
            "watch_region": self.region,
            # "|" means OR in TMDB filters.
            "with_watch_providers": "|".join(str(p) for p in sorted(set(provider_ids))),
            "with_watch_monetization_types": "flatrate",
            "include_adult": "false",
            "page": str(page),
            **CATEGORIES[media_type][category],
        }
        if category == "new":
            params[_RELEASE_FIELD[media_type]] = date.today().isoformat()
        return _page(await self._get(f"/discover/{media_type}", params), media_type)

    async def search(self, query: str, page: int = 1) -> Page:
        """Movies and series matching the query (people are left out)."""
        params = {
            "query": query,
            "language": self.language,
            "include_adult": "false",
            "page": str(page),
        }
        data = await self._get("/search/multi", params)
        return Page(
            titles=[
                Title.from_api(item, item["media_type"])
                for item in data.get("results", [])
                if item.get("media_type") in MEDIA_TYPES
            ],
            page=int(data.get("page", 1)),
            total_pages=min(int(data.get("total_pages", 1)), 500),
        )

    async def streaming_provider_ids(self, media_type: str, tmdb_id: int) -> set[int]:
        """Provider ids that stream a title (flatrate) in the configured region (cached)."""
        key = (media_type, tmdb_id)
        if (cached := self._providers.get(key)) is not None:
            return cached
        async with self._limit:
            data = await self._get(f"/{media_type}/{tmdb_id}/watch/providers")
        region = (data.get("results") or {}).get(self.region) or {}
        found = {int(p["provider_id"]) for p in region.get("flatrate", [])}
        self._providers[key] = found
        return found

    async def providers_for(self, titles: Iterable[Title]) -> list[set[int] | None]:
        """Streaming provider ids per title; None where the lookup failed."""
        results = await asyncio.gather(
            *(self.streaming_provider_ids(t.media_type, t.tmdb_id) for t in titles),
            return_exceptions=True,
        )
        return [r if isinstance(r, set) else None for r in results]

    async def search_on_providers(
        self,
        query: str,
        provider_ids: Iterable[int],
        start_page: int = 1,
        min_results: int = 10,
        max_pages: int = 3,
    ) -> tuple[list[tuple[Title, set[int]]], int | None]:
        """Search the whole TMDB catalog, keep titles streamable on any of the providers.

        TMDB search cannot filter by provider, so each result is checked. Reads up to
        max_pages TMDB pages until min_results matches are found. Returns the matches with
        the matching provider ids, and the TMDB page to continue from (None at the end).
        """
        wanted = set(provider_ids)
        matches: list[tuple[Title, set[int]]] = []
        page = start_page
        for _ in range(max_pages):
            result = await self.search(query, page)
            checked = await self.providers_for(result.titles)
            for title, providers in zip(result.titles, checked, strict=True):
                if providers and (hit := providers & wanted):
                    matches.append((title, hit))
            if not result.has_more:
                return matches, None
            page += 1
            if len(matches) >= min_results:
                break
        return matches, page

    async def title(self, media_type: str, tmdb_id: int) -> Title:
        data = await self._get(f"/{media_type}/{tmdb_id}", {"language": self.language})
        return Title.from_api(data, media_type)

    async def _english(self, path: str) -> dict[str, Any] | None:
        """English data to fill in missing translations; None if not needed or failed."""
        if self.language.startswith("en"):
            return None
        try:
            return await self._get(path, {"language": "en-US"})
        except TmdbError:
            return None

    async def details(self, media_type: str, tmdb_id: int) -> dict[str, Any]:
        """Details page data of a movie or series (see details_from_api)."""
        path = f"/{media_type}/{tmdb_id}"
        result = details_from_api(await self._get(path, {"language": self.language}), media_type)
        if not result["overview"] and (english := await self._english(path)):
            result["overview"] = english.get("overview") or ""
        return result

    async def season(self, tmdb_id: int, season_number: int) -> dict[str, Any]:
        """Episodes of a season (see season_from_api)."""
        path = f"/tv/{tmdb_id}/season/{season_number}"
        result = season_from_api(await self._get(path, {"language": self.language}))
        missing = [e for e in result["episodes"] if not e["overview"]]
        if missing and (english := await self._english(path)):
            overviews = {
                e["number"]: e["overview"] for e in season_from_api(english)["episodes"]
            }
            for episode in missing:
                episode["overview"] = overviews.get(episode["number"], "")
        return result


def _image(path: str | None, size: str) -> str | None:
    return f"{IMAGE_URL}{size}{path}" if path else None


def details_from_api(data: dict[str, Any], media_type: str) -> dict[str, Any]:
    """JSON for the details page. Ratings with fewer than 10 votes are left out."""
    title = Title.from_api(data, media_type)
    votes = int(data.get("vote_count") or 0)
    average = data.get("vote_average")
    result: dict[str, Any] = {
        "media_type": media_type,
        "tmdb_id": title.tmdb_id,
        "title": title.title,
        "year": title.year,
        "tagline": data.get("tagline") or "",
        "overview": data.get("overview") or "",
        "genres": [g["name"] for g in data.get("genres") or [] if g.get("name")],
        "rating": round(float(average), 1) if average and votes >= 10 else None,
        "poster": title.poster_url(),
        "backdrop": _image(data.get("backdrop_path"), "w780"),
    }
    if media_type == MOVIE:
        result["runtime"] = data.get("runtime") or None
        return result

    run_times = data.get("episode_run_time") or []
    seasons = [
        {
            "number": int(s["season_number"]),
            "name": s.get("name") or f"Staffel {s['season_number']}",
            "episode_count": int(s.get("episode_count") or 0),
            "year": (s.get("air_date") or "")[:4] or None,
        }
        for s in data.get("seasons") or []
        if s.get("episode_count")
    ]
    # Specials (season 0) last.
    seasons.sort(key=lambda s: (s["number"] == 0, s["number"]))
    result.update(
        runtime=run_times[0] if run_times else None,
        seasons=seasons,
        number_of_seasons=data.get("number_of_seasons"),
        number_of_episodes=data.get("number_of_episodes"),
    )
    return result


def season_from_api(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "number": data.get("season_number"),
        "name": data.get("name") or "",
        "episodes": [
            {
                "number": int(e["episode_number"]),
                "name": e.get("name") or "",
                "overview": e.get("overview") or "",
                "still": _image(e.get("still_path"), "w300"),
                "air_date": e.get("air_date") or None,
                "runtime": e.get("runtime") or None,
            }
            for e in data.get("episodes") or []
        ],
    }


def _page(data: dict[str, Any], media_type: str) -> Page:
    return Page(
        titles=[Title.from_api(m, media_type) for m in data.get("results", [])],
        page=int(data.get("page", 1)),
        # TMDB never serves more than 500 pages.
        total_pages=min(int(data.get("total_pages", 1)), 500),
    )
