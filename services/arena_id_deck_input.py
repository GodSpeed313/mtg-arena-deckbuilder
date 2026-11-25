"""Strict, opt-in Arena-ID zone JSON input; no name or printing substitution."""
import json

from mtgadb.model import Deck
from services.exporter import DeckImportResult, ImportIssue


def import_arena_id_json(text, con):
    """Accept main/sideboard/commander arrays of {cardId, quantity} rows.

    Null zones mean empty. Companion semantics are not represented by Deck,
    so only a null or empty companions field is accepted. Invalid input never
    exposes a partially imported deck. Duplicate rows in a zone are rejected.
    """
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError("Non-finite JSON number")

    try:
        data = json.loads(text, object_pairs_hook=unique, parse_constant=nonfinite)
        if (type(data) is not dict or "main" not in data
                or set(data) - {"main", "sideboard", "commander", "companions"}):
            raise ValueError("Expected Arena-ID zone object with a main field")
        companion = data.get("companions")
        if companion is not None and companion != []:
            raise ValueError("Nonempty companions are not supported")
        zones = {}
        for zone in ("main", "sideboard", "commander"):
            rows = data.get(zone)
            if rows is None:
                rows = []
            if type(rows) is not list:
                raise ValueError("Zone must be an array or null")
            zones[zone] = {}
            for row in rows:
                if type(row) is not dict or set(row) != {"cardId", "quantity"}:
                    raise ValueError("Expected cardId and quantity fields only")
                arena_id, quantity = row["cardId"], row["quantity"]
                if any(type(v) is not int or v <= 0 for v in (arena_id, quantity)):
                    raise ValueError("Arena ID and quantity must be positive integers")
                if arena_id in zones[zone]:
                    raise ValueError("Duplicate printing in zone")
                if con.execute("SELECT 1 FROM printings p JOIN cards c ON c.title_id=p.title_id "
                               "WHERE p.arena_id=?", (arena_id,)).fetchone() is None:
                    return DeckImportResult(Deck(), (ImportIssue(
                        0, "unknown_printing", "Arena printing ID is unavailable."),))
                zones[zone][arena_id] = quantity
        return DeckImportResult(Deck(name="Imported Deck", **zones))
    except (ValueError, OverflowError, RecursionError):
        return DeckImportResult(Deck(), (ImportIssue(
            0, "invalid_arena_id_json", "Invalid Arena-ID zone JSON; no deck imported."),))
