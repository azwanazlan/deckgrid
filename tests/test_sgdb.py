"""Tests for the SteamGridDB client (no network required)."""

import pytest

from deckgrid.core.sgdb import SGDBClient, SGDBError


def test_missing_key_raises_before_any_request():
    client = SGDBClient("")
    assert client.has_key is False
    with pytest.raises(SGDBError):
        client.search_games("half life")


def test_key_is_stripped():
    client = SGDBClient("   abc123   ")
    assert client.api_key == "abc123"
    assert client.has_key is True
