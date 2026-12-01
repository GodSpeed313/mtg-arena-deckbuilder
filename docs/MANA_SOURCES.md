# Opt-in mana-source report (M2)

Run `python -B workbench.py --database <canonical.db> mana-sources <deck.txt>
--structural-store <structural-facts.sqlite>`. For preserved Arena-ID zone JSON,
add `--input-format arena-id-json`. Output is JSON on stdout; redirect it outside
the repository. Both source stores use SQLite URI `mode=ro`, `query_only=ON`,
and before/after SHA-256 checks. No existing command calls this feature.

Canonical `source_printing_id` must bind exactly to structural `GrpId` and
`TitleId`. Basic land subtypes come from raw SubType enums and formatted English
localizations, never color identity or a name. Mismatches fail closed.

Only intrinsic subtype production and exact tap-only single-symbol, two-choice,
or one-mana-of-any-color clauses are confirmed. Trailing text makes that output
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

Entry clauses are quoted, not evaluated. No matching clause means unknown,
never untapped. A later untap effect does not change the quoted entry clause.

Pip demand repeats exactly the small loop in `deck_evaluation.automatic_flags`
instead of invoking its unrelated analysis/scoring flags. Only main nonlands
with known types contribute; each color in a hybrid symbol contributes once.
The focused tests compare the counts against that existing function on all five
preserved decks (external fixtures are required for that check).

Land-drop probabilities use exact integer combinations and Fraction arithmetic,
plus a four-decimal display. They assume random order, no mulligans, extra draws,
or BO1 hand smoothing. Unresolved main-deck cards keep their quantities in deck
size but invalidate a definitive land count, so probabilities remain unknown.
Exact printing failures never silently substitute a different printing. Reports
still complete with unresolved cards and unknown land abilities. These facts
are not eligibility, colored-source probabilities, scores or recommendations.
