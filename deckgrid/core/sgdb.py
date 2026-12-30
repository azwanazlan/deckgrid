"""Minimal SteamGridDB API v2 client."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import httpx

BASE_URL = "https://www.steamgriddb.com/api/v2"


class SGDBError(Exception):
    """Raised for SteamGridDB API and network problems."""


@dataclass
class Game:
    id: int
    name: str
    types: list[str] = field(default_factory=list)
    verified: bool = False


@dataclass
class ImageResult:
    id: int
    score: int
    styles: list[str] = field(default_factory=list)
    url: str = ""
    thumb: str = ""
    tags: list[str] = field(default_factory=list)
    author: str = ""
    width: int = 0
    height: int = 0


class SGDBClient:
    """Talks to the SteamGridDB API using a personal API key."""

    def __init__(self, api_key: str, timeout: float = 30.0):
        self.api_key = (api_key or "").strip()
        self.timeout = timeout

    @property
    def has_key(self) -> bool:
        return bool(self.api_key)

    def _request(self, path: str, params: dict[str, Any] | None = None) -> Any:
        if not self.api_key:
            raise SGDBError(
                "No SteamGridDB API key configured. Add one in Settings."
            )

        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            with httpx.Client(
                timeout=self.timeout, follow_redirects=True
            ) as client:
                response = client.get(
                    BASE_URL + path, params=params, headers=headers
                )
        except httpx.HTTPError as exc:
            raise SGDBError(f"Network error: {exc}") from exc

        if response.status_code == 401:
            raise SGDBError("SteamGridDB rejected the API key (401).")
        if response.status_code == 429:
            raise SGDBError(
                "SteamGridDB rate limit reached (429). Try again shortly."
            )
        if response.status_code == 404:
            raise SGDBError("SteamGridDB returned 404 (not found).")

        try:
            payload = response.json()
        except ValueError:
            raise SGDBError(
                f"SteamGridDB returned invalid JSON (HTTP {response.status_code})."
            ) from None

        if not payload.get("success", True):
            errors = payload.get("errors") or []
            message = ", ".join(str(e) for e in errors) or "Unknown SteamGridDB error."
            raise SGDBError(message)

        return payload.get("data", payload.get("success"))

    def search_games(self, term: str) -> list[Game]:
        """Return autocomplete matches for *term*."""
        data = self._request(f"/search/autocomplete/{quote(term, safe='')}")
        games: list[Game] = []
        for item in data or []:
            games.append(
                Game(
                    id=int(item.get("id", 0)),
                    name=str(item.get("name", "")),
                    types=list(item.get("types") or []),
                    verified=bool(item.get("verified")),
                )
            )
        return games

    def _images(
        self,
        kind: str,
        game_id: int,
        *,
        dimensions: tuple[str, ...] = (),
        types: tuple[str, ...] = ("static",),
        styles: tuple[str, ...] = (),
        nsfw: bool = False,
        humor: bool = False,
        epilepsy: bool = False,
    ) -> list[ImageResult]:
        params: dict[str, Any] = {
            "nsfw": "true" if nsfw else "false",
            "humor": "true" if humor else "false",
            "epilepsy": "true" if epilepsy else "false",
        }
        if dimensions:
            params["dimensions"] = ",".join(dimensions)
        if types:
            params["types"] = ",".join(types)
        if styles:
            params["styles"] = ",".join(styles)

        data = self._request(f"/{kind}/game/{game_id}", params=params)
        results: list[ImageResult] = []
        for item in data or []:
            author = item.get("author") or {}
            results.append(
                ImageResult(
                    id=int(item.get("id", 0) or 0),
                    score=int(item.get("score", 0) or 0),
                    styles=list(item.get("style") or []),
                    url=str(item.get("url", "")),
                    thumb=str(item.get("thumb", "")),
                    tags=list(item.get("tags") or []),
                    author=author.get("name", "") if isinstance(author, dict) else "",
                    width=int(item.get("width") or 0),
                    height=int(item.get("height") or 0),
                )
            )
        return results

    def grids(
        self, game_id: int, dimensions: tuple[str, ...], **kwargs: Any
    ) -> list[ImageResult]:
        return self._images("grids", game_id, dimensions=dimensions, **kwargs)

    def heroes(
        self, game_id: int, dimensions: tuple[str, ...], **kwargs: Any
    ) -> list[ImageResult]:
        return self._images("heroes", game_id, dimensions=dimensions, **kwargs)

    def logos(self, game_id: int, **kwargs: Any) -> list[ImageResult]:
        return self._images("logos", game_id, **kwargs)
