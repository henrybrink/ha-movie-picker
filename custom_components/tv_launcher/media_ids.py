"""Media content ids used in the media browser and the dashboard card (no HA imports).

  ""                                  root: list of providers
  "netflix"                           provider: list of categories
  "netflix/popular/2"                 category page 2
  "netflix/search/2/die%20welle"      search the whole catalog for "die welle",
                                      continuing at TMDB search page 2
  "netflix/movie/27205"               playable movie (TMDB id)
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, unquote

SEARCH = "search"


@dataclass(frozen=True)
class MediaId:
    provider: str | None = None
    category: str | None = None
    page: int = 1
    tmdb_id: int | None = None
    query: str | None = None

    @property
    def is_movie(self) -> bool:
        return self.tmdb_id is not None

    def __str__(self) -> str:
        if self.provider is None:
            return ""
        if self.tmdb_id is not None:
            return f"{self.provider}/movie/{self.tmdb_id}"
        if self.category is None:
            return self.provider
        if self.category == SEARCH:
            return f"{self.provider}/{SEARCH}/{self.page}/{quote(self.query or '', safe='')}"
        return f"{self.provider}/{self.category}/{self.page}"


def parse_media_id(value: str | None) -> MediaId:
    if not value:
        return MediaId()
    parts = value.strip("/").split("/")
    try:
        if len(parts) == 1:
            return MediaId(provider=parts[0])
        if len(parts) == 3 and parts[1] == "movie":
            return MediaId(provider=parts[0], tmdb_id=int(parts[2]))
        if len(parts) == 4 and parts[1] == SEARCH:
            page = int(parts[2])
            query = unquote(parts[3]).strip()
            if page < 1 or not query:
                raise ValueError
            return MediaId(provider=parts[0], category=SEARCH, page=page, query=query)
        if len(parts) in (2, 3) and parts[1] != SEARCH:
            page = int(parts[2]) if len(parts) == 3 else 1
            if page < 1:
                raise ValueError
            return MediaId(provider=parts[0], category=parts[1], page=page)
    except ValueError:
        pass
    raise ValueError(f"Invalid media id: {value!r}")
