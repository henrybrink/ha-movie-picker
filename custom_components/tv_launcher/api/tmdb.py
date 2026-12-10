"""Minimal TMDB client: browse a provider's catalog and search titles.

Data about which provider streams a title comes from JustWatch via TMDB and must be
attributed to JustWatch. Each user brings their own TMDB API key.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import aiohttp

API_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p/"
TIMEOUT = aiohttp.ClientTimeout(total=15)

# TMDB category key -> discover parameters.
CATEGORIES: dict[str, dict[str, str]] = {
    "popular": {"sort_by": "popularity.desc"},
    "new": {"sort_by": "primary_release_date.desc", "vote_count.gte": "20"},
    "top_rated": {"sort_by": "vote_average.desc", "vote_count.gte": "500"},
}


class TmdbError(Exception):
    """TMDB request failed."""


class TmdbAuthError(TmdbError):
    """The API key was rejected."""


@dataclass(frozen=True)
class Movie:
    tmdb_id: int
    title: str
    year: str | None
    poster_path: str | None

    @property
    def label(self) -> str:
        return f"{self.title} ({self.year})" if self.year else self.title

    def poster_url(self, size: str = "w342") -> str | None:
        return f"{IMAGE_URL}{size}{self.poster_path}" if self.poster_path else None

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> Movie:
        date = data.get("release_date") or ""
        return cls(
            tmdb_id=int(data["id"]),
            title=data.get("title") or data.get("original_title") or str(data["id"]),
            year=date[:4] or None,
            poster_path=data.get("poster_path"),
        )


@dataclass(frozen=True)
class Page:
    movies: list[Movie]
    page: int
    total_pages: int

    @property
    def has_more(self) -> bool:
        return self.page < self.total_pages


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
        # TMDB id -> provider ids streaming it in the region (per session, small).
        self._providers: dict[int, set[int]] = {}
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

    async def discover(self, provider_id: int, category: str, page: int = 1) -> Page:
        """Movies streamable (flatrate) on a provider in the configured region."""
        params = {
            "language": self.language,
            "watch_region": self.region,
            "with_watch_providers": str(provider_id),
            "with_watch_monetization_types": "flatrate",
            "include_adult": "false",
            "page": str(page),
            **CATEGORIES[category],
        }
        return _page(await self._get("/discover/movie", params))

    async def search(self, query: str, page: int = 1) -> Page:
        params = {
            "query": query,
            "language": self.language,
            "include_adult": "false",
            "page": str(page),
        }
        return _page(await self._get("/search/movie", params))

    async def streaming_provider_ids(self, tmdb_id: int) -> set[int]:
        """Provider ids that stream a movie (flatrate) in the configured region (cached)."""
        if (cached := self._providers.get(tmdb_id)) is not None:
            return cached
        async with self._limit:
            data = await self._get(f"/movie/{tmdb_id}/watch/providers")
        region = (data.get("results") or {}).get(self.region) or {}
        found = {int(p["provider_id"]) for p in region.get("flatrate", [])}
        self._providers[tmdb_id] = found
        return found

    async def search_on_provider(
        self,
        query: str,
        provider_id: int,
        start_page: int = 1,
        min_results: int = 10,
        max_pages: int = 3,
    ) -> tuple[list[Movie], int | None]:
        """Search the whole TMDB catalog, keep titles streamable on the provider.

        TMDB search cannot filter by provider, so each result is checked. Reads up to
        max_pages TMDB pages until min_results matches are found. Returns the matches
        and the TMDB page to continue from (None when there are no more results).
        """
        matches: list[Movie] = []
        page = start_page
        for _ in range(max_pages):
            result = await self.search(query, page)
            checked = await asyncio.gather(
                *(self.streaming_provider_ids(m.tmdb_id) for m in result.movies),
                return_exceptions=True,
            )
            matches.extend(
                movie
                for movie, providers in zip(result.movies, checked, strict=True)
                if isinstance(providers, set) and provider_id in providers
            )
            if not result.has_more:
                return matches, None
            page += 1
            if len(matches) >= min_results:
                break
        return matches, page

    async def movie(self, tmdb_id: int) -> Movie:
        return Movie.from_api(await self._get(f"/movie/{tmdb_id}", {"language": self.language}))


def _page(data: dict[str, Any]) -> Page:
    return Page(
        movies=[Movie.from_api(m) for m in data.get("results", [])],
        page=int(data.get("page", 1)),
        # TMDB never serves more than 500 pages.
        total_pages=min(int(data.get("total_pages", 1)), 500),
    )
