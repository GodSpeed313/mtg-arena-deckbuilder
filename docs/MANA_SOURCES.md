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

## M3.1 entry conditions (opt-in version `mana-sources.3`)

The additive `entry_condition` field describes one exact reviewed entry family,
parameters, verbatim complete rules text, matched character offsets and source
identity. The finite literal catalog lives in `services/mana_conditions.py`.
Matching uses complete rules text, including both sentences of shock/reveal
clauses. Only the reviewed standalone keyword prefixes Hexproof and Hideaway 4
are allowed before a clause. Near misses, nested/granted clauses, additional
conflicting entry clauses, incomplete evidence and linked/anomalous faces stay
unknown. Existing entry evidence, production abilities, unknown lines and
probabilities are retained; the only existing top-level value changed is version.

Families are always tapped; basic-count (Basic supertype and Land type); check
(structural land subtypes); fast/slow (exact other-land battlefield thresholds);
early-turn (explicit window); shock (optional entry life cost); and reveal
(exact card predicate, without an assumed Land type). A recognized family does
not interpret unrelated remaining text. Unsupported predicates remain unknown.

Each reported land adds a `composition` record. Recognized conditional families
retain these assessment outcomes:
`composition_support_present`, `insufficient_qualifying_cards`, `unknown`, or
`not_composition_dependent`. The first only establishes resolved main-deck
composition support, never actual condition satisfaction. Qualifying copies
are deduplicated across subtype alternatives and exclude one entering copy.
Sideboard/commander cards do not count. Unresolved, linked, incomplete or
potentially type-changing evidence remains uncertain unless enough reliable
qualifying copies are already present. Changeling and lexical type-change
indicators withhold certainty; they do not implement type-changing rules.

Always-tapped and supported `no_entry_clause` descriptions receive
`not_applicable`. Fast, slow, early-turn and shock families retain
`not_composition_dependent`; unknown entry families remain `unknown`.
The summary adds `assessment_scope_copies`: mutually exclusive `conditional`,
`not_applicable` and `unknown` counts that sum to resolved full land copies.
A conditional land with an unknown assessment still counts as conditional. Both the family and composition records always state
`actual_entry_state: "not evaluated"` and `conditions_evaluated: false`.
`entry_condition_summary` counts families and outcomes by full main-deck land
copies. It does not replace the legacy entry or unknown-line counts.

Focused tests: `python -B -m unittest tests.test_mana_sources tests.test_mana_conditions -v`.
Historical integration remains explicitly configured as described above.
No production restrictions/costs, utility, battlefield simulation, scoring or
colored-source probabilities are added.

## M3.2 production details (`mana-sources.3.2`)

The finite reviewed literal catalogs in `mana_production_restrictions.py` add
partial production only for the observed tap/pay-one-life and generic-one/tap
output clauses. This is not a general cost grammar. Unsupported costs, output
shapes, quoted/granted text and linked/anomalous evidence remain unknown.

Affected ability records add `activation_cost` (verbatim cost, tap requirement,
generic mana, life payment, affordability not evaluated), `source_provenance`
(title, source printing and one-based line index), and `unresolved_remainder`.
Supported remainder prefixes additionally add `spending_restriction` (verbatim
text and OR-separated purposes with explicit type/subtype/supertype predicates)
or `damage_effect` (amount, recipient, verbatim text). Damage is an effect, not
a life-payment cost. Neither affordability nor spending legality is evaluated.

Original `text`, `remainder`, and every existing ability's confirmed/partial
status remain unchanged. New costly abilities are always partial, even with an
empty remainder. Unapproved trailing conditions remain explicitly unresolved;
a costly line with such a remainder also stays in unknown-line diagnostics.
Chosen-type restrictions are not interpreted. Structuring a remainder never
makes a partial line fully recognized for entry purposes.

M3.1 entry evidence, `no_entry_clause`, families and composition records are
computed before production enrichment and retained unchanged. Existing default
commands do not invoke this opt-in feature. Land-drop models are unchanged.
`production_condition_copies` counts distinct full main-deck land copies with
life payment, additional generic mana, structured spending restriction or damage.
These overlapping categories are not mana amounts, affordability, net available
mana or reliable casting capacity. Existing per-color and any-color counts still
deduplicate copies; separate abilities are retained (including all three White
Lotus Hideout abilities). Any-color remains separate from fixed-color counts.
