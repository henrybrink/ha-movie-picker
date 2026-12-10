"""Netflix on LG webOS.

Format confirmed on Henry's TV (2026-12-10):
  contentId = "m=http://api.netflix.com/catalog/titles/movies/<ID>&source_type=4"
"""

from __future__ import annotations

import re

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
    app_id = "netflix"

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
