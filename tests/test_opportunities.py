from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

from mtgadb import canonical
from mtgadb.model import Card, CardPrinting, Deck
from services.intelligence import analyze_deck
from services.opportunities import (consider_opportunities, source_opportunity,
    require_source_opportunity, evaluate_candidate, policy_comparison, VERSION)
from services.preference_policy import build_preference_policy
from tests import test_candidates as fixture_candidates
from tests import test_deck_review as fixture_review
import workbench


class OpportunityTests(unittest.TestCase):
    def setUp(self):
        fixture_candidates.CandidatePoolTests.setUp(self)

    def run_for(self, deck, **kwargs):
        return consider_opportunities(analyze_deck(deck, self.con), deck, self.con, **kwargs)

    def pool(self, result, family):
        return next(p for p in result['pools'] if p['source_opportunity']['finding']['dependency_id'] == family)

    def test_allowlist_positive_and_negative_reciprocal_fixtures(self):
        cases = [(601, 'dependency.plus1_counters.v2', 5),
                 (801, 'dependency.creature_token_entry.v2', 7),
                 (801, 'dependency.creature_token_sacrifice.v2', 10),
                 (1201, 'dependency.spell_cast.v1', 11)]
        for printing, family, expected in cases:
            with self.subTest(family=family):
                result = self.run_for(Deck(main={printing: 2}))
                pool = self.pool(result, family)
                candidate = next(c for c in pool['candidates'] if c['title_id'] == expected)
                self.assertEqual(candidate['evaluation']['outcome'], 'supported_for_consideration')
                self.assertTrue(all(p['payoff_title_id'] == expected for p in candidate['compatibility']))
                self.assertTrue(candidate['evaluation']['potential_contributions'])
                self.assertIn('format_legality', candidate['unresolved_eligibility'])
                self.assertIsNone(candidate['evaluation']['operator_assessment']['grade'])
                # With no in-deck enabler this family cannot be searched.
                self.assertFalse(any(p['source_opportunity']['finding']['dependency_id'] == family
                                     for p in self.run_for(Deck(main={1501: 1}))['pools']))

    def test_counter_self_target_and_noncreature_token_negative(self):
        canonical.load_cards(self.con, [Card(20, 'Self Counter', types='Creature',
            rules_text='Put a +1/+1 counter on this creature.'),
            Card(24, 'Self Listener', types='Creature', rules_text=
                 'Whenever one or more +1/+1 counters are put on Self Listener, draw a card.')])
        canonical.load_printings(self.con, [CardPrinting(i*100+1, i, 'LEG', str(i), 'common') for i in (20,24)])
        pool = self.pool(self.run_for(Deck(main={2001: 1})), 'dependency.plus1_counters.v2')
        self.assertIn(24, [c['title_id'] for c in pool['incompatible_candidates']])
        # Tokens of the wrong kind cannot create a creature-token-entry opportunity.
        result = self.run_for(Deck(main={901: 1}))
        self.assertFalse(any(c['title_id'] == 7 for p in result['pools'] for c in p['candidates']))
        # Intrinsic-only board without an enabler is not an opportunity.
        self.assertFalse(self.run_for(Deck(main={301: 1}))['pools'])

    def test_wrong_payoff_shapes_for_each_family(self):
        texts = [
            'Whenever one or more +1/+1 counters are put on a creature an opponent controls, draw a card.',
            'Whenever a creature token enters the battlefield under an opponent\'s control, draw a card.',
            'Sacrifice this creature: Draw a card.',
            'Whenever an opponent casts an instant or sorcery spell, draw a card.',
        ]
        canonical.load_cards(self.con, [Card(30+i, 'Negative '+str(i), types='Creature', rules_text=t)
                                       for i,t in enumerate(texts)])
        canonical.load_printings(self.con, [CardPrinting((30+i)*100+1,30+i,'LEG',str(i),'common') for i in range(4)])
        result = self.run_for(Deck(main={601:2,801:2,1201:2}))
        self.assertTrue(result['pools'])
        self.assertFalse({30,31,32,33} & {c['title_id'] for p in result['pools'] for c in p['candidates']})

    def test_many_compatible_counter_routes_without_supported_draw_abstain(self):
        canonical.load_cards(self.con, [Card(40, 'Counter Scry', types='Enchantment', rules_text=
            'Whenever one or more +1/+1 counters are put on a creature you control, scry 1.')])
        canonical.load_printings(self.con, [CardPrinting(4001,40,'LEG','40','common')])
        pool = self.pool(self.run_for(Deck(main={601:4})), 'dependency.plus1_counters.v2')
        candidate = next(c for c in pool['candidates'] if c['title_id']==40)
        self.assertTrue(candidate['compatibility'])
        self.assertEqual(candidate['evaluation']['outcome'], 'insufficient_evidence')

    def test_contract_tampering_and_strict_need_distinction(self):
        deck = Deck(main={1201: 1})
        analysis = analyze_deck(deck, self.con)
        finding = analysis['zones']['main']['needs'][0]
        source = source_opportunity(analysis, 'main', finding)
        self.assertEqual(require_source_opportunity(source, analysis), source)
        for field, value in [('opportunity_source_version', 'bad'), ('zone', 'sideboard'),
                             ('source_identity', {}), ('extra', 1)]:
            bad = deepcopy(source); bad[field] = value
            with self.subTest(field=field), self.assertRaises((ValueError, KeyError)):
                require_source_opportunity(bad, analysis)
        with self.assertRaises(ValueError):
            consider_opportunities(analysis, Deck(main={1201: 2}), self.con)
        bad = deepcopy(analysis); bad['zones']['main']['needs'][0]['existing_side']['copy_count'] = 100
        with self.assertRaises(ValueError):
            consider_opportunities(bad, deck, self.con)
        from services.evidence_scope import require_source_need
        with self.assertRaises(ValueError):
            require_source_need(source)

    def test_unsupported_family_and_sideboard_are_reported(self):
        canonical.load_cards(self.con, [Card(23, 'Life Body', types='Creature', rules_text='You gain 3 life.')])
        canonical.load_printings(self.con, [CardPrinting(2301, 23, 'LEG', '23', 'common')])
        result = self.run_for(Deck(main={2301: 1}, sideboard={1201: 1}))
        self.assertTrue(result['original_opportunities'])
        self.assertTrue(all(not o['enabled'] for o in result['original_opportunities']))
        self.assertFalse(result['pools'])

    def test_eligibility_limits_and_truncation(self):
        canonical.load_cards(self.con, [Card(21, 'A Spell Payoff', types='Enchantment', color_identity='UG',
            rules_text='Whenever you cast an instant or sorcery spell, draw a card.'),
            Card(22, 'Z Spell Payoff', types='Enchantment', color_identity='R',
            rules_text='Whenever you cast an instant or sorcery spell, draw a card.')])
        canonical.load_printings(self.con, [CardPrinting(i*100+1, i, 'LEG', str(i), 'common') for i in (21,22)])
        deck = Deck(main={1201: 1}, sideboard={2201: 4})
        all_pool = self.pool(self.run_for(deck, allowed_colors=frozenset('UG'), limit_per_opportunity=None), 'dependency.spell_cast.v1')
        self.assertEqual([c['title_id'] for c in all_pool['candidates']], [21,11])
        self.assertIn('color_identity_incompatible', all_pool['summary']['excluded_reasons'])
        self.assertIn('playset_cap_reached', all_pool['summary']['excluded_reasons'])
        limited = self.pool(self.run_for(deck, allowed_colors=frozenset('UG'), limit_per_opportunity=1), 'dependency.spell_cast.v1')
        self.assertTrue(limited['summary']['truncated'])
        self.assertEqual(limited['summary']['included'],2)
        self.assertEqual(limited['candidates'][0]['title_id'],21)
        for bad in (0, -1, True):
            with self.assertRaises(ValueError): self.run_for(deck, limit_per_opportunity=bad)

    def test_prism_shaped_relationship_count_is_not_contribution(self):
        pool = self.pool(self.run_for(Deck(main={1201: 4, 801: 4, 601: 4})), 'dependency.spell_cast.v1')
        c = pool['candidates'][0]
        # Preserve numerous compatibility records but remove any modeled benefit.
        empty = {'abilities': []}
        result = evaluate_candidate(empty, c['compatibility'] * 100, pool['source_opportunity'])
        self.assertEqual(result['outcome'], 'insufficient_evidence')
        self.assertFalse(result['potential_contributions'])
        self.assertEqual(result['comparator'], 'retain_existing_deck')
        self.assertEqual(result['dimensions']['independent_capability']['state'], 'unknown')

    def test_unestablished_routes_cannot_supply_favorable_evidence(self):
        pool = self.pool(self.run_for(Deck(main={1201: 1})), 'dependency.spell_cast.v1')
        candidate = pool['candidates'][0]
        from services.intelligence import classify_card
        from mtgadb.query import CardQueryEngine
        card = CardQueryEngine(self.con).by_arena_id(1101)
        pairs = deepcopy(candidate['compatibility'])
        for pair in pairs: pair['support'] = 'unestablished'
        self.assertEqual(evaluate_candidate(classify_card(card), pairs, pool['source_opportunity'])['outcome'], 'insufficient_evidence')

    def test_policy_applicability_unknowns_and_no_promotion(self):
        fx = json.loads((__import__('pathlib').Path(__file__).parent/'fixtures/deck_review_6r.json').read_text())
        policy = build_preference_policy(fx['preference'])
        pool = self.pool(self.run_for(Deck(main={1201: 1})), 'dependency.spell_cast.v1')
        a = pool['candidates'][0]; b = deepcopy(a); b['title_id']=999; b['name']='Other'
        result = policy_comparison([a,b], policy, pool['source_opportunity'])
        self.assertTrue(result['applicability'])
        self.assertNotIn('recommendable', json.dumps(result))
        # Use the registry's existing mana criterion and policy declaration structure.
        from services.preference_policy import PREFERENCE_CRITERIA
        criterion = next(c for c in PREFERENCE_CRITERIA if c.criterion_id=='criterion.mana.value.v1')
        declaration = {k: deepcopy(policy[k]) for k in ('policy_id','policy_source','scope','eligibility_handling','rules','serialization')}
        rule = declaration['rules'][0]
        rule.update(criterion_id=criterion.criterion_id, criterion_source=criterion.source(), prerequisite={},
                    behavior={'kind':'lexicographic_order','direction':'prefer_lower'},unknown_behavior='indeterminate')
        declaration['rules']=[rule]
        policy=build_preference_policy(declaration)
        b['canonical_facts']['mana_value']=None
        compared=policy_comparison([a,b],policy,pool['source_opportunity'])
        self.assertEqual(compared['pairwise_results'][0]['status'],'indeterminate')


class OpportunityIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixture_review.DeckReviewTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)

    def test_default_unchanged_and_opportunity_mode_ceiling(self):
        f=self.fx
        default=f.run_review()
        self.assertEqual(default,f.run_review(opportunity_mode=False))
        self.assertNotIn('opportunity_mode_version',default)
        f.theme('no_need')
        enabled=f.run_review(opportunity_mode=True,proposal_policy_path=None)
        self.assertEqual(enabled['run_status'],'completed')
        self.assertEqual(enabled['opportunity_mode_version'],VERSION)
        self.assertIn('opportunities',enabled['artifacts'])
        self.assertNotIn('recommendation',enabled['artifacts'])
        self.assertNotIn('proposal_result_projection',enabled['artifacts'])
        self.assertEqual(f.run_review(opportunity_mode=True)['run_status'],'input_error')
        self.assertEqual(f.run_review(opportunity_mode='yes')['run_status'],'input_error')

    def test_cli_flag_and_text_render(self):
        f=self.fx; f.theme('no_need')
        output=io.StringIO()
        with redirect_stdout(output):
            result=workbench.main(['--database',str(f.db),'review-deck',str(f.deck),'--opportunities'])
        self.assertEqual(result,0)
        self.assertIn(VERSION,output.getvalue())
