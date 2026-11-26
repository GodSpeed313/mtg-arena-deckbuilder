"""Opt-in A5 opportunity consideration. Never a recommendation or execution input."""
from copy import deepcopy
from itertools import combinations

from mtgadb import canonical
from mtgadb.deck_identity import build_deck_snapshot_identity
from mtgadb.query import CardQueryEngine
from services.intelligence import analyze_deck, classify_card
from services.dependencies import DEPENDENCIES, _pairs, dependency_findings
from services.needs import needs_findings
from services.evidence_scope import encoded, require_dependency_versions, context_view
from services.candidates import candidate_rows, _printing_facts, _deck_title_counts
from services.candidate_facts import _canonical_facts
from services.candidate_ordering import _compare_pair
from services.preference_policy import build_preference_policy

VERSION = "opportunity-consideration.1"
FAMILIES = frozenset({
    "dependency.spell_cast.v1", "dependency.plus1_counters.v2",
    "dependency.creature_token_entry.v2", "dependency.creature_token_sacrifice.v2",
})
_DEFINITIONS = {d.dependency_id: d for d in DEPENDENCIES}
_INVARIANT_CRITERIA = frozenset({
    "criterion.mana.value.v1", "criterion.package.named_presence.v1",
    "criterion.package.count.v1", "criterion.eligibility.unresolved_presence.v1",
    "criterion.ownership.known_presence.v1", "criterion.copy.finite_capacity_presence.v1",
    "criterion.copy.unlimited_presence.v1",
})
LIMITATIONS = [
    "Consideration only; no recommendation, swap, slot, quantity or execution advice.",
    "Retaining the existing deck is the only comparator; no net improvement is established.",
    "Independent capability, redundancy and opportunity costs remain unresolved.",
    "A draw payoff does not establish early singleton access or resolve a human concern.",
    "Unknown legality and ownership remain unknown; cards may be unowned.",
]


def source_opportunity(analysis, zone, finding):
    """Bind an observed opportunity to its exact A5 snapshot, never a source_need."""
    require_dependency_versions(analysis)
    if (zone != "main" or finding.get("finding_type") != "unused_support_opportunity"
            or finding.get("dependency_id") not in FAMILIES
            or finding.get("dependency_state") != "enabler_without_payoff"
            or finding.get("existing_side_name") != "enabler"
            or finding.get("missing_side_name") != "payoff"):
        raise ValueError("unsupported opportunity source")
    originals = analysis["zones"][zone]["needs"]
    projected = needs_findings(dependency_findings(analysis["zones"][zone]["cards"]),
                               finding["evidence_boundary"])
    if not any(encoded(f) == encoded(finding) for f in projected):
        raise ValueError("opportunity contradicts dependency evidence")
    if sum(encoded(f) == encoded(finding) for f in originals) != 1:
        raise ValueError("opportunity does not match source analysis")
    return {"opportunity_source_version": VERSION, "zone": zone,
            "source_identity": {k: deepcopy(analysis[k]) for k in (
                "analyzed_deck_identity", "analysis_version", "dependency_model_version", "needs_model_version")},
            "finding": deepcopy(finding)}


def require_source_opportunity(value, analysis):
    if type(value) is not dict or set(value) != {
            "opportunity_source_version", "zone", "source_identity", "finding"}:
        raise ValueError("malformed opportunity contract")
    expected = source_opportunity(analysis, value["zone"], value["finding"])
    if encoded(value) != encoded(expected):
        raise ValueError("opportunity identity or version mismatch")
    return expected


def evaluate_candidate(classified, pairs, source):
    """Require an established positive draw effect, not an edge-count benefit."""
    contributions = []
    prerequisites = []
    for pair in pairs:
        producer = context_view(pair["enabler_evidence"]["dependency_context"])
        payoff = context_view(pair["payoff_evidence"]["dependency_context"])
        prerequisites.append({"enabler": producer, "payoff": payoff})
        origin = pair["payoff_evidence"]["dependency_context"]["origin"]
        for ability in classified["abilities"]:
            if ability["ability_id"] != origin.get("ability_id"):
                continue
            if pair["support"] == "unestablished" or ability["parse_status"] != "supported":
                continue
            for effect in ability["effects"]:
                if (effect["kind"] == "draw" and effect.get("controller") == "you"
                        and effect.get("friendly") is True
                        and type(effect.get("amount")) is int and effect["amount"] > 0):
                    item = {"ability_id": ability["ability_id"], "effect": deepcopy(effect),
                            "claim": "Potential card draw when the recorded prerequisites hold; not net card advantage."}
                    if item not in contributions:
                        contributions.append(item)
    return {"outcome": "supported_for_consideration" if contributions else "insufficient_evidence",
            "potential_contributions": contributions, "prerequisites": prerequisites,
            "dimensions": {
                "relevance": {"state": "established_fact", "rationale":
                    "The candidate payoff can use the recorded in-deck enabler route.",
                    "human_goals": "not supplied to recognition; no goal alignment inferred"},
                "reliability": {"state": "limited_evidence", "rationale":
                    "Prerequisites and copies are recorded; frequency, draw timing and availability are not established."},
                "impact": {"state": "limited_evidence" if contributions else "unknown",
                           "evidence": contributions},
                "independent_capability": {"state": "unknown", "rationale": "Standalone strength is not evaluated."},
                "redundancy": {"state": "unknown", "rationale": "Repeated edges are not independent value or sufficiency."},
                "opportunity_cost": {"state": "unknown", "rationale": "No replacement comparison; retain the existing deck."}},
            "comparator": "retain_existing_deck", "limitations": deepcopy(LIMITATIONS),
            "operator_assessment": {"grade": None, "reason": None}}


def policy_comparison(candidates, policy, source):
    """Reuse lexicographic mechanics only for invariant existing criterion meanings."""
    if policy is None:
        return {"status": "no_declared_preference", "applicability": [], "pairwise_results": []}
    fields = ("policy_id", "policy_source", "scope", "eligibility_handling", "rules", "serialization")
    validated = build_preference_policy({k: policy[k] for k in fields})
    if encoded(validated) != encoded(policy):
        raise ValueError("policy is not normalized")
    scoped = (not policy["scope"]["zones"] or source["zone"] in policy["scope"]["zones"]) and not policy["scope"]["need_keys"]
    applicability = [{"policy_rule_id": r["policy_rule_id"], "criterion_id": r["criterion_id"],
                      "state": "applicable" if scoped and r["criterion_id"] in _INVARIANT_CRITERIA else "inapplicable",
                      "reason": "candidate invariant meaning unchanged" if scoped and r["criterion_id"] in _INVARIANT_CRITERIA
                      else "need-specific criterion or scope does not apply to opportunities"} for r in policy["rules"]]
    filtered = deepcopy(policy)
    filtered["rules"] = [r for r, a in zip(policy["rules"], applicability) if a["state"] == "applicable"]
    titles, signals = [], {}
    for c in candidates:
        titles.append({"title_id": c["title_id"], "name": c["name"], "canonical_facts": c["canonical_facts"],
                       "package_ids": c["package_ids"]})
        ids = []
        if c["unresolved_eligibility"]:
            ids.append("fit.eligibility.unresolved_dimensions_present.v1")
        if c["eligibility"]["ownership"]["status"] == "known":
            ids.append("fit.ownership.known.v1")
        cap = c["eligibility"]["playset"]["remaining_capacity"]
        ids.append("fit.copy.unlimited.v1" if cap is None else "fit.copy.remaining_capacity_positive.v1")
        signals[c["title_id"]] = [{"signal_id": i, "evidence": deepcopy(c["eligibility"])} for i in ids]
    pairs = []
    if filtered["rules"]:
        key = {"zone": source["zone"], "finding_id": source["finding"]["finding_id"],
               "dependency_id": source["finding"]["dependency_id"]}
        for left, right in combinations(titles, 2):
            pair = _compare_pair(key, left, right, filtered, signals, {c["title_id"]: [] for c in candidates})
            pair["opportunity_key"] = pair.pop("need_key")
            pairs.append(pair)
    return {"status": "pairwise_preference_only" if pairs else "no_applicable_criteria" if not filtered["rules"] else "no_comparative_preference",
            "policy_id": policy["policy_id"], "applicability": applicability, "pairwise_results": pairs,
            "limitation": "Candidate preference is not a recommendation or evidence of net improvement."}


def consider_opportunities(analysis, deck, con, *, format_name=None, allowed_colors=None,
                           limit_per_opportunity=50, preference_policy=None):
    require_dependency_versions(analysis)
    if build_deck_snapshot_identity(deck) != analysis.get("analyzed_deck_identity"):
        raise ValueError("deck identity mismatch")
    # Public inputs cannot forge opportunities, quantities, coverage or features.
    if encoded(analysis) != encoded(analyze_deck(deck, con)):
        raise ValueError("analysis does not reproduce from the canonical snapshot")
    if limit_per_opportunity is not None and (type(limit_per_opportunity) is not int or limit_per_opportunity <= 0):
        raise ValueError("candidate limit must be positive or all")
    format = canonical.get_format(con, format_name) if format_name else None
    if format_name and format is None:
        raise ValueError("format is unavailable")
    engine = CardQueryEngine(con)
    cards = engine.find(order_by="LOWER(c.name), c.title_id")
    classified = {c.title_id: classify_card(c) for c in cards}
    legal = {c.title_id for c in engine.find(format=format.name)} if format else None
    printings, counts = _printing_facts(con), _deck_title_counts(con, deck)
    pools, observations = [], []
    for zone, content in analysis["zones"].items():
        for finding in content["needs"]:
            if finding["finding_type"] != "unused_support_opportunity":
                continue
            enabled = zone == "main" and finding["dependency_id"] in FAMILIES
            observations.append({"zone": zone, "finding": deepcopy(finding), "enabled": enabled,
                                 "reason": "enabled" if enabled else "unsupported_family_or_zone"})
            if not enabled:
                continue
            source = source_opportunity(analysis, zone, finding)
            require_source_opportunity(source, analysis)
            definition = _DEFINITIONS[finding["dependency_id"]]
            matches, routes, incompatible = [], {}, []
            for card in cards:
                candidate = classified[card.title_id]
                features = [f for f in candidate["features"] if f["rule_id"] in definition.payoff_rule_ids
                            and f["relationship"] == definition.payoff_relationship]
                if not features:
                    continue
                # Isolate candidate payoff features; only actual deck cards supply enablers.
                rows = [dict(c, features=[f for f in c["features"] if f["rule_id"] in definition.enabler_rule_ids])
                        for c in content["cards"]]
                rows.append(dict(candidate, features=features, quantity=0))
                pairs = [p for p in _pairs(rows, definition) if p["payoff_title_id"] == card.title_id]
                if not pairs:
                    incompatible.append({"title_id": card.title_id, "name": card.name, "reason": "no_reciprocal_compatible_route"})
                    continue
                routes[card.title_id] = pairs
                matches.append((card, features))
            required = {"feature_rule_ids": list(definition.payoff_rule_ids), "matching_semantics": "any",
                        "relationship": definition.payoff_relationship}
            excluded_candidates = []
            included, excluded, unresolved = candidate_rows(matches, con=con, format=format, legal_title_ids=legal,
                allowed_colors=allowed_colors, collection=None, printings=printings, current_counts=counts,
                zone=zone, required_feature=required, exclusion_records=excluded_candidates)
            included.sort(key=lambda c: (c["name"].casefold(), c["title_id"]))
            returned = included[:limit_per_opportunity] if limit_per_opportunity else included
            by_id = {c.title_id: c for c in cards}
            for c in returned:
                classified_card = classified[c["title_id"]]
                c.update(canonical_facts=_canonical_facts(by_id[c["title_id"]]),
                         package_ids=sorted(p["package_id"] for p in classified_card["functional_packages"]),
                         compatibility=deepcopy(routes[c["title_id"]]))
                c["evaluation"] = evaluate_candidate(classified_card, c["compatibility"], source)
            pools.append({"source_opportunity": source, "candidates": returned,
                "incompatible_candidates": incompatible, "excluded_candidates": excluded_candidates,
                "summary": {"matched_compatible": len(matches), "included": len(included), "returned": len(returned),
                            "excluded_reasons": dict(excluded), "unresolved_reasons": dict(unresolved),
                            "truncated": len(returned) < len(included)},
                "policy": policy_comparison(returned, preference_policy, source)})
    return {"opportunity_mode_version": VERSION, "analyzed_deck_identity": deepcopy(analysis["analyzed_deck_identity"]),
            "allowlist": sorted(FAMILIES), "original_opportunities": observations, "pools": pools,
            "candidate_limit": limit_per_opportunity, "ordering": "casefolded_name_then_title_id_non_ranking",
            "maximum_outcome": "supported_for_consideration", "limitations": deepcopy(LIMITATIONS)}
