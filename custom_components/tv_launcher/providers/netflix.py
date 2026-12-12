"""Netflix on LG webOS.

Title format confirmed for movies on Henry's TV (2026-12-10); used for series too,
NOT yet confirmed for series:
  contentId = "m=http://api.netflix.com/catalog/titles/movies/<ID>&source_type=4"

Search format used by other projects, NOT yet confirmed on an LG TV:
  contentId = "m=https://www.netflix.com/search?q=<query>&source_type=4"
"""

from __future__ import annotations

import re
from urllib.parse import quote

from .base import LaunchRequest, Provider, ProviderError

# Matches netflix.com/title/<id>, /watch/<id>, ?jbv=<id> or a bare numeric id.
_URL_RE = re.compile(r"(?:/(?:title|watch)/|[?&]jbv=)(\d{5,})")
_ID_RE = re.compile(r"^\s*(\d{5,})\s*$")


def extract_netflix_id(content: str) -> str:
    content = str(content)
    if m := _ID_RE.match(content):
        return m.group(1)
    if "netflix" in content.lower() and (m := _URL_RE.search(content)):
        return m.group(1)
    raise ProviderError(f"No Netflix title ID found in: {content!r}")


class NetflixProvider(Provider):
    key = "netflix"
    name = "Netflix"
    app_id = "netflix"
    # Netflix, Netflix basic with Ads
    tmdb_provider_ids = (8, 1796)
    # Netflix ID, used for movies and series alike.
    wikidata_property = "P1874"

    def build(self, content: str) -> LaunchRequest:
        title_id = extract_netflix_id(content)
        return LaunchRequest(
            app_id=self.app_id,
            params={
                "contentId": (
                    "m=http://api.netflix.com/catalog/titles/movies/"
                    f"{title_id}&source_type=4"
                )
            },
        )

    def build_search(self, query: str) -> LaunchRequest | None:
        return LaunchRequest(
            app_id=self.app_id,
            params={
                "contentId": (
                    f"m=https://www.netflix.com/search?q={quote(query)}&source_type=4"
                )
            },
        )
