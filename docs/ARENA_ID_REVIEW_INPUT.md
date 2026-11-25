# Opt-in Arena-ID JSON review input

`workbench.py review-deck` defaults to the existing Arena text importer.
Choose `--input-format arena-id-json` explicitly to review a frozen zone JSON
file. The Python equivalent is `review_deck(..., input_format="arena-id-json")`.
The adapter does not detect formats from filenames or alter recognition.

```json
{"main":[{"cardId":93901,"quantity":2}],"sideboard":null,"commander":null,"companions":null}
```

`main` is required. The three supported zones accept row arrays or null;
omitted optional zones are empty. Each row contains exactly `cardId` and
`quantity`, both positive integers (booleans and numeric strings are rejected).
Exact printing IDs, quantities and zones pass directly to the existing Deck
model. No name matching, preferred-printing selection or text round-trip occurs.

Duplicate JSON keys, duplicate printing rows within a zone, unknown fields,
unavailable printings, malformed JSON and nonempty companions fail closed.
Companion semantics are not represented by this bounded Deck model. An invalid
input never reaches partial deck analysis. Existing database snapshot and
read-only review controls apply to both input paths.

An imported identity does not establish legality, ownership, mana compatibility,
strategic recognition or usefulness. Existing explicit preference/context and
proposal requirements are unchanged. Tests cover full-report parity with text,
printing/zone identity, CLI opt-in, rejection cases and the frozen Crimson Forest
encoding using an isolated synthetic catalog.
