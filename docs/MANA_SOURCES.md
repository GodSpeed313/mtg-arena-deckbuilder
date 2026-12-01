# Opt-in mana-source report (M2.1)

Run `python -B workbench.py --database <canonical.db> mana-sources <deck.txt>
--structural-store <structural-facts.sqlite>`. For preserved Arena-ID zone JSON,
add `--input-format arena-id-json`. Output is JSON on stdout; redirect it outside
the repository. Both source stores use SQLite URI `mode=ro`, `query_only=ON`,
and before/after SHA-256 checks. No existing command calls this feature.

Canonical `source_printing_id` must bind exactly to structural `GrpId` and
`TitleId`. Basic land subtypes come from raw SubType enums and formatted English
localizations, never color identity or a name. Mismatches fail closed.

Only intrinsic subtype production and exact tap-only single-symbol, two-choice,
or one-mana-of-any-color clauses are confirmed. M2.1 also confirms exactly
`{T}: Add {X}, {Y}, or {Z}.` with literal W/U/B/R/G/C symbols and no trailing
text. This does not support extra costs, simultaneous outputs or granted text. Trailing text makes that output
partial, with the exact remainder retained. Alternatives count each possible
color once per copy, never as simultaneous mana. Any-color counts are separate;
partial-only counts do not duplicate confirmed sources for the same color.
Every other ability line remains unknown, including utility-only text, without
being interpreted as a mana output. A known output can coexist with unknowns.

Linked/modal and anomalous cards do not supply inferred colors. Linked cards
with a land face have a separate `linked_or_modal_land_option` category: the
structural contract does not establish all layout codes, so modality is not
guessed. Nonprimary linked land faces never count as full land copies; a
nonland front is not counted merely because a linked face is a land. Primary
land type lines still count once even when their production is unknown.

Entry clauses are quoted, not evaluated (`conditions_evaluated: false`).
`no_entry_clause` requires complete bound structural fields, no hidden abilities,
a primary unlinked nonanomalous source and fully confirmed text without unknown
lines. Empty text qualifies only for a structurally Basic land with no visible
abilities and intrinsic production. Incomplete, linked, anomalous, modal,
partially recognized or ambiguous evidence stays unknown. This describes
supported absence of an explicit clause, never guaranteed untapped entry.
Existing entry clauses and their conditions remain verbatim; a later untap
effect does not change them.

The opt-in report version is `mana-sources.1.1`. Each fact retains full
`source_rules_text`; each unknown retains its reason, text and one-based
`source_index`, including blocked whole-card evidence split into lines. The
`kind` precedence is `entry_clause` for already-captured entry evidence,
`possible_mana_unrecognized` for whole words Add or mana (case insensitive),
then `other`. These are lexical diagnostics: neither possible mana nor other
establishes what an ability does, and neither creates recognized production.
`production_diagnostic` separates no recognized production, recognized with
possible mana unknowns, recognized with entry/other unknowns, and recognized
without unknowns. Reports add `production_diagnostic_copies` (exclusive full
main-land copy categories) and `unknown_line_copy_counts` (line occurrences
weighted by copies), plus `no_entry_clause` in entry counts. Unknown lines
remain available in `unknown_lands`; no utility interpretation is introduced.

Pip demand repeats exactly the small loop in `deck_evaluation.automatic_flags`
instead of invoking its unrelated analysis/scoring flags. Only main nonlands
with known types contribute; each color in a hybrid symbol contributes once.
Portable handwritten fixtures compare explicit expected demands against both
implementations, including hybrid costs, zones, missing types/costs and lands.
Historical integration is separate and optional: set
`MANA_SOURCES_INTEGRATION_CONFIG` to a JSON file with `database`,
`structural_store`, and exactly five `decks`. Each deck specifies `input`,
`format` (`arena-text` or `arena-id-json`), `sha256`, `unresolved_main_copies`
and `pip_counts` (W/U/B/R/G). Missing configuration or inputs explicitly skips
that integration test; malformed configuration or changed inputs fail. No
personal paths or exported historical decks are required by unit tests.

Land-drop probabilities use exact integer combinations and Fraction arithmetic,
plus a four-decimal display. They assume random order, no mulligans, extra draws,
or BO1 hand smoothing. Unresolved main-deck cards keep their quantities in deck
size but invalidate a definitive land count, so probabilities remain unknown.
Exact printing failures never silently substitute a different printing. Reports
still complete with unresolved cards and unknown land abilities. These facts
are not eligibility, colored-source probabilities, scores or recommendations.
