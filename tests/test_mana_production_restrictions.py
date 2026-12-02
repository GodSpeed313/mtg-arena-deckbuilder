"""Portable M3.2 cases, including full report pipeline and frozen entry semantics."""
import json
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from tests.test_mana_conditions import row, facts
from services.mana_source_report import build_report, deck_rows
from services import mana_production_restrictions as production

WHITE_LOTUS = ('{T}: Add {C}.\n'
               '{T}: Add one mana of any color. Spend this mana only to cast a Lesson or Shrine spell.\n'
               '{1}, {T}: Add one mana of any color.')


class ManaProductionRestrictionTests(unittest.TestCase):
    def test_exact_life_costs_and_alternatives(self):
        for outputs in ['G','B','U','R','W','UR','BG','WB','RW','GU','BR']:
            text='{T}, Pay 1 life: Add '+' or '.join('{'+c+'}' for c in outputs)+'.'
            with self.subTest(text=text):
                f=facts(row(1,text));a=f['abilities'][0]
                self.assertEqual(a['output'],list(outputs));self.assertEqual(a['alternatives'],len(outputs)>1)
                self.assertEqual(a['status'],'partial');self.assertEqual(a['activation_cost']['life_payment'],1)
                self.assertEqual(a['activation_cost']['generic_mana'],0)
                self.assertFalse(a['activation_cost']['affordability_evaluated'])
                self.assertFalse(f['unknowns']);self.assertEqual(f['entry']['status'],'unknown')

    def test_any_color_costs_and_three_alternatives(self):
        for text,life,generic in [('{T}, Pay 1 life: Add one mana of any color.',1,0),
                                  ('{1}, {T}: Add one mana of any color.',0,1)]:
            a=facts(row(1,text))['abilities'][0]
            self.assertTrue(a['any_color']);self.assertEqual(a['output'],[])
            self.assertEqual(a['status'],'partial');self.assertEqual(a['activation_cost']['life_payment'],life)
            self.assertEqual(a['activation_cost']['generic_mana'],generic);self.assertTrue(a['activation_cost']['tap'])
        a=facts(row(1,'{1}, {T}: Add {U}, {B}, or {R}.'))['abilities'][0]
        self.assertEqual(a['output'],['U','B','R']);self.assertTrue(a['alternatives'])
        self.assertEqual(a['status'],'partial')

    def test_supported_restriction_categories(self):
        cases=[('cast a creature spell.',dict(category='spell_type',card_types_all=['Creature'])),
               ('cast a Dragon creature spell.',dict(category='creature_type',card_types_all=['Creature'],subtypes_any=['Dragon'])),
               ('cast a Lesson or Shrine spell.',dict(category='named_spell_categories',subtypes_any=['Lesson','Shrine'])),
               ('cast a legendary spell.',dict(category='supertype',supertypes_all=['Legendary'])),
               ('cast an instant or sorcery spell.',dict(category='spell_type',card_types_any=['Instant','Sorcery']))]
        for suffix,predicate in cases:
            rem=' Spend this mana only to '+suffix
            a=facts(row(1,'{T}: Add one mana of any color.'+rem))['abilities'][0]
            self.assertEqual(a['spending_restriction']['purposes'],[dict(action='cast_spell',predicate=predicate)])
            self.assertEqual(a['remainder'],rem);self.assertEqual(a['unresolved_remainder'],'')
            self.assertEqual(a['status'],'partial')
        text='{T}: Add one mana of any color. Spend this mana only to cast a Hero spell or to activate an ability of a Hero source.'
        a=facts(row(1,text))['abilities'][0]
        self.assertEqual([p['action'] for p in a['spending_restriction']['purposes']],['cast_spell','activate_ability'])
        self.assertEqual(a['spending_restriction']['purpose_operator'],'or')

    def test_damage_is_not_payment(self):
        for n in [1,3]:
            text='{T}: Add one mana of any color. This land deals '+str(n)+' damage to you.'
            a=facts(row(1,text))['abilities'][0]
            self.assertEqual(a['damage_effect']['amount'],n);self.assertEqual(a['damage_effect']['recipient'],'you')
            self.assertFalse(a['damage_effect']['evaluated']);self.assertEqual(a['activation_cost']['life_payment'],0)
            self.assertEqual(a['status'],'partial');self.assertEqual(a['text'],text)
        a=facts(row(1,'{T}, Pay 1 life: Add {G}.'))['abilities'][0]
        self.assertNotIn('damage_effect',a)

    def test_unknown_tail_and_provenance_survive(self):
        tail=' Activate only if you control an artifact.'
        text='{T}, Pay 1 life: Add one mana of any color.'+tail
        f=facts(row(9,text));a=f['abilities'][0]
        self.assertEqual(a['remainder'],tail);self.assertEqual(a['unresolved_remainder'],tail)
        self.assertEqual(a['source_provenance'],dict(title_id=9,source_printing_id=9,source_index=1))
        self.assertEqual(f['unknowns'][0]['text'],text)
        self.assertEqual(f['unknowns'][0]['unresolved_remainder'],tail)
        text='{1}, {T}: Add one mana of any color. Spend this mana only to cast a Vampire spell. Draw a card.'
        a=facts(row(1,text))['abilities'][0]
        self.assertIn('spending_restriction',a);self.assertEqual(a['unresolved_remainder'],' Draw a card.')
        self.assertTrue(a['remainder'].startswith(' Spend this mana'))

    def test_unapproved_costs_and_outputs_stay_unknown(self):
        cases=['{T}, Pay 2 life: Add {G}.','{2}, {T}: Add one mana of any color.',
               '{1}, {T}: Add {G}.','{1}, {T}, Pay 1 life: Add one mana of any color.',
               '{T}, Sacrifice this land: Add {R}.','{T}, Pay 1 life: Add {R}{W}.',
               '{1}, {T}: Add {W}, {U}, or {B}.','{T}, Pay 1 life: Add one mana of the chosen color.',
               '{T}, Pay 1 life: Add {G} for each creature you control.',
               '{1}, {T}: Add two mana in any combination of colors.']
        for text in cases:
            with self.subTest(text=text):
                f=facts(row(1,text));self.assertFalse(f['abilities']);self.assertEqual(f['unknowns'][0]['text'],text)

    def test_quoted_granted_and_unrelated_abilities_rejected(self):
        for text in ['Other lands have "{1}, {T}: Add one mana of any color."',
                     'Other lands have "\n{1}, {T}: Add one mana of any color.\n"',
                     'If you control a creature:\n{1}, {T}: Add one mana of any color.',
                     'Whenever a creature dies, {T}, Pay 1 life: Add {G}.',
                     '{T}: Draw a card. Spend this mana only to cast a creature spell.']:
            with self.subTest(text=text):self.assertFalse(facts(row(1,text))['abilities'])

    def test_unsupported_predicates_and_compounds_remain_partial(self):
        for tail in [' Spend this mana only to cast a creature spell of the chosen type.',
                     ' Spend this mana only to cast a red spell.',
                     ' This land deals 2 damage to you.',
                     '  Spend this mana only to cast a creature spell.']:
            a=facts(row(1,'{T}: Add one mana of any color.'+tail))['abilities'][0]
            self.assertEqual(a['status'],'partial');self.assertEqual(a['remainder'],tail)
            self.assertNotIn('spending_restriction',a);self.assertNotIn('damage_effect',a)

    def test_linked_and_anomalous_costs_not_promoted(self):
        for kwargs in [dict(linked=True),dict(anomaly=1)]:
            f=facts(row(1,'{1}, {T}: Add one mana of any color.',**kwargs))
            self.assertFalse(f['abilities']);self.assertTrue(f['unknowns'])

    def test_entry_and_composition_match_pre_enrichment(self):
        texts=[WHITE_LOTUS,'{T}: Add {U} or {R}. This land deals 1 damage to you.',
               '{T}: Add one mana of any color. Spend this mana only to cast a creature spell.',
               'This land enters tapped unless you control a Plains.\n{T}, Pay 1 life: Add {W}.',
               '{T}: Add {C}.']
        for text in texts:
            r=row(1,text);bindings=SimpleNamespace(bind=lambda c:r['binding'])
            with patch.object(production,'enrich_production',side_effect=lambda f:f):
                before=build_report([r],[],bindings)
            after=build_report([r],[],bindings)
            self.assertEqual(before['land_facts'][0]['entry'],after['land_facts'][0]['entry'])
            self.assertEqual(before['land_facts'][0]['entry_condition'],after['land_facts'][0]['entry_condition'])
            self.assertEqual(before['entry_condition_summary'],after['entry_condition_summary'])
        self.assertEqual(facts(row(1,texts[1]))['entry']['status'],'unknown')
        self.assertEqual(facts(row(1,texts[2]))['entry']['status'],'unknown')

    def test_white_lotus_full_pipeline_and_copy_deduplication(self):
        fixture=row(7,WHITE_LOTUS)
        con=sqlite3.connect(':memory:');self.addCleanup(con.close);con.row_factory=sqlite3.Row
        con.execute('CREATE TABLE cards(title_id INTEGER,name TEXT,types TEXT,rules_text TEXT,anomaly_count INTEGER,source_printing_id INTEGER,mana_cost TEXT,cmc INTEGER)')
        con.execute('CREATE TABLE printings(arena_id INTEGER,title_id INTEGER)')
        con.execute('INSERT INTO cards VALUES(?,?,?,?,?,?,?,?)',(7,'White Lotus Hideout','Land',WHITE_LOTUS,0,7,'',0))
        con.execute('INSERT INTO printings VALUES(7,7)')
        rows,missing=deck_rows(json.dumps({'main':[{'cardId':7,'quantity':4}]}),con,'arena-id-json')
        report=build_report(rows,missing,SimpleNamespace(bind=lambda c:fixture['binding']))
        abilities=report['land_facts'][0]['abilities']
        self.assertEqual(len(abilities),3)
        self.assertEqual([a['status'] for a in abilities],['confirmed','partial','partial'])
        self.assertEqual(abilities[0]['output'],['C'])
        self.assertEqual(abilities[1]['spending_restriction']['purposes'][0]['predicate']['subtypes_any'],['Lesson','Shrine'])
        self.assertEqual(abilities[2]['activation_cost']['generic_mana'],1)
        self.assertEqual([a['source_provenance']['source_index'] for a in abilities[1:]],[2,3])
        self.assertEqual(report['confirmed_land_copies'],4)
        self.assertEqual(report['sources_per_color']['C'],dict(confirmed=4,partial_only=0))
        self.assertEqual(report['any_color_sources'],dict(confirmed=0,partial_only=4))
        self.assertEqual(report['production_condition_copies'],dict(life_payment=0,additional_generic_mana=4,spending_restricted=4,damage=0))
        self.assertEqual(report['entry_condition_summary']['assessment_scope_copies']['unknown'],4)

    def test_partial_and_confirmed_color_deduplication(self):
        r=row(1,'{T}: Add {U} or {R}.\n{T}, Pay 1 life: Add {U} or {R}.',quantity=4)
        report=build_report([r],[],SimpleNamespace(bind=lambda c:r['binding']))
        for color in 'UR':self.assertEqual(report['sources_per_color'][color],dict(confirmed=4,partial_only=0))
        self.assertEqual(report['production_condition_copies']['life_payment'],4)
