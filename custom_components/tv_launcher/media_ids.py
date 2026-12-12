"""Media content ids used in the media browser and the catalog dialog (no HA imports).

The first part is the scope: a selected streaming service (its TMDB provider id) or
"all" for every selected service.

  ""                            root: "all" and one folder per selected service
  "8"                           scope: categories for movies and series
  "8/movie/popular/2"           movies, category "popular", page 2
  "all/tv/new/1"                series on any selected service
  "all/search/2/die%20welle"    search movies and series for "die welle",
                                continuing at TMDB search page 2
  "8/movie/27205"               playable movie (TMDB id) on service 8
  "all/tv/1399"                 playable series; the service is picked when played
  "netflix/movie/27205"         playable, from v0.4 (provider key instead of TMDB id)
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, unquote

ALL = "all"
SEARCH = "search"
MEDIA_TYPES = ("movie", "tv")


@dataclass(frozen=True)
class MediaId:
    scope: str | None = None
    media_type: str | None = None
    category: str | None = None
    page: int = 1
    tmdb_id: int | None = None
    query: str | None = None

    @property
    def is_title(self) -> bool:
        return self.tmdb_id is not None

    @property
    def is_search(self) -> bool:
        return self.category == SEARCH

    def __str__(self) -> str:
        if self.scope is None:
            return ""
        if self.tmdb_id is not None:
            return f"{self.scope}/{self.media_type}/{self.tmdb_id}"
        if self.category == SEARCH:
            return f"{self.scope}/{SEARCH}/{self.page}/{quote(self.query or '', safe='')}"
        if self.category is None:
            return self.scope
        return f"{self.scope}/{self.media_type}/{self.category}/{self.page}"


def parse_media_id(value: str | None) -> MediaId:
    if not value:
        return MediaId()
    parts = value.strip("/").split("/")
    scope = parts[0]
    try:
        if not scope:
            raise ValueError
        if len(parts) == 1:
            return MediaId(scope)
        if len(parts) == 4 and parts[1] == SEARCH:
            page = int(parts[2])
            query = unquote(parts[3]).strip()
            if page < 1 or not query:
                raise ValueError
            return MediaId(scope, category=SEARCH, page=page, query=query)
        if parts[1] in MEDIA_TYPES and len(parts) == 3 and parts[2].isdigit():
            return MediaId(scope, media_type=parts[1], tmdb_id=int(parts[2]))
        if parts[1] in MEDIA_TYPES and len(parts) in (3, 4) and parts[2] != SEARCH:
            page = int(parts[3]) if len(parts) == 4 else 1
            if page < 1 or parts[2].isdigit():
                raise ValueError
            return MediaId(scope, media_type=parts[1], category=parts[2], page=page)
    except ValueError:
        pass
    raise ValueError(f"Invalid media id: {value!r}")
