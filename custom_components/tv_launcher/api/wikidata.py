"""Resolve TMDB ids to streaming provider ids via Wikidata (CC0, no key needed)."""

from __future__ import annotations

import asyncio
import re
from typing import Iterable

import aiohttp

SPARQL_URL = "https://query.wikidata.org/sparql"
USER_AGENT = "TVLauncher-HomeAssistant/0.5 (https://github.com/henrybrink/ha-movie-picker)"
TIMEOUT = aiohttp.ClientTimeout(total=30)

# Wikidata properties holding the TMDB id, per TMDB media type.
TMDB_PROPERTIES = {"movie": "P4947", "tv": "P4983"}

_PROPERTY_RE = re.compile(r"^P\d+$")


class WikidataError(Exception):
    """Wikidata query failed."""


def build_query(property_id: str, tmdb_ids: Iterable[int], media_type: str = "movie") -> str:
    if not _PROPERTY_RE.match(property_id):
        raise ValueError(f"Invalid property id: {property_id}")
    tmdb_property = TMDB_PROPERTIES[media_type]
    values = " ".join(f'"{int(i)}"' for i in tmdb_ids)
    return (
        "SELECT ?tmdb ?pid WHERE { "
        f"VALUES ?tmdb {{ {values} }} "
        f"?item wdt:{tmdb_property} ?tmdb ; wdt:{property_id} ?pid . "
        "}"
    )


def parse_result(data: dict) -> dict[int, str]:
    """First provider id per TMDB id."""
    found: dict[int, str] = {}
    for row in data.get("results", {}).get("bindings", []):
        try:
            tmdb_id = int(row["tmdb"]["value"])
            pid = row["pid"]["value"]
        except (KeyError, ValueError):
            continue
        found.setdefault(tmdb_id, pid)
    return found


class WikidataResolver:
    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def provider_ids(
        self, property_id: str, tmdb_ids: Iterable[int], media_type: str = "movie"
    ) -> dict[int, str]:
        ids = sorted({int(i) for i in tmdb_ids})
        if not ids:
            return {}
        try:
            async with self._session.get(
                SPARQL_URL,
                params={"query": build_query(property_id, ids, media_type), "format": "json"},
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/sparql-results+json",
                },
                timeout=TIMEOUT,
            ) as resp:
                if resp.status >= 400:
                    raise WikidataError(f"Wikidata returned HTTP {resp.status}")
                return parse_result(await resp.json(content_type=None))
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise WikidataError(f"Wikidata request failed: {err}") from err
