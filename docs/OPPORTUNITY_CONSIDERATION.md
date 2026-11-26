# Opt-in opportunity consideration v1

Use `workbench.py review-deck <input> --opportunities`, or
`review_deck(..., opportunity_mode=True)`. Default behavior is unchanged.
Every enabled report, including input errors, records
`opportunity_mode_version: opportunity-consideration.1`. The JSON artifact is
`artifacts.opportunities`; the text summary displays its outcomes.

This mode consumes existing Analysis 5 observations only. Its main-zone
allowlist is spell cast, +1/+1 counters, creature-token entry, and creature-token
sacrifice. Other opportunity families/zones remain explicitly unsupported.
It uses a separate source-opportunity contract, verifies the analysis against
the same canonical snapshot, and checks actual in-deck enablers against candidate
payoffs using existing compatibility rules. It does not change strict needs,
recognition, scoring or eligibility semantics. Shared neutral eligibility code
preserves format/color/copy/printing/ownership rules. The existing candidate
limit applies after compatibility and eligibility, in nonstrategic name/ID
order; truncation and exclusions are reported. `--candidate-limit all` remains
explicitly unlimited.

The maximum outcome is `supported_for_consideration`. The initial bounded
contribution evaluator requires an established route and a fully supported,
positive friendly draw effect on the matching payoff ability. This is potential
draw under recorded prerequisites, not net card advantage or proof of usefulness.
Other compatible effects remain `insufficient_evidence`; absence of this narrow
evidence is not evidence that the card is bad. Numerous edges alone never pass.

Each item preserves both sides' prerequisites, contribution evidence, relevance
to the observed route, and unresolved reliability, independent strength,
redundancy and opportunity costs. Human goals are not passed to recognition.
Retaining the deck is the sole comparator. No swaps, slots, quantities, net
improvement or resolution of singleton-access concerns are inferred. Operator
grades and reasons remain null. Unknown legality/ownership stay unknown, and
consideration can include unowned cards.

Existing candidate-invariant mana/package/eligibility/ownership/copy criteria
retain their meanings and reuse the lexicographic comparison mechanics. Need-
specific scope, observed-need count and need-specific support criteria are
explicitly inapplicable, never relabeled. Unknown applicable values follow the
declared unknown behavior; no hidden tie breaker is added. Pairwise preferences
are not recommendations. With no applicable criteria, candidates are listed
without preference.

Opportunity mode returns before the strict recommendation/proposal pipeline and
rejects proposal-policy inputs. No final recommendation, proposal or execution
is produced. Analysis 6–8 integration, new recognition, legality integration,
weights and deck mutation are outside this version.
