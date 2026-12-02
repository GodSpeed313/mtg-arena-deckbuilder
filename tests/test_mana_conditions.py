"""Handwritten M3.1 cases; no generated expected inventory classifications."""
import unittest
from types import SimpleNamespace
from services.mana_sources import mana_facts
from services.mana_conditions import composition_assessment
from services.mana_source_report import build_report


def row(title, text='', *, quantity=1, types=('Land',), subtypes=(), basic=False,
        complete=True, linked=False, anomaly=0, zone='main'):
    card=dict(title_id=title, name='Fixture '+str(title), types=' '.join(types),
              rules_text=text, anomaly_count=anomaly, source_printing_id=title,
              mana_cost='', cmc=0)
    binding=dict(title_id=title, source_printing_id=title, types=list(types),
                 subtypes=list(subtypes), basic=basic, entry_source_complete=complete,
                 linked=linked, primary=1, partners=[], no_visible_abilities=not text)
    return dict(card=card, binding=binding, title_id=title, arena_id=title,
                quantity=quantity, zone=zone)


def facts(r):
    return mana_facts(r['card'], r['binding'])


def assess(entering, others=(), missing=0):
    rows=[entering,*others]
    bindings=SimpleNamespace(bind=lambda c:next(r['binding'] for r in rows if r['card'] is c))
    return composition_assessment(facts(entering),entering,rows,missing,bindings)


class ManaConditionTests(unittest.TestCase):
    def test_handwritten_positive_families(self):
        cases=[
            ('This land enters tapped.','always_tapped',{}),
            ('This land enters tapped unless you control two or more basic lands.','basic_count',{'minimum':2}),
            ('This land enters tapped unless you control a Plains or an Island.','check',{'land_subtypes':['Plains','Island']}),
            ('This land enters tapped unless you control two or fewer other lands.','fast',{'maximum_other_lands':2}),
            ('This land enters tapped unless you control two or more other lands.','slow',{'minimum_other_lands':2}),
            ("This land enters tapped unless it's your first, second, or third turn of the game.",'early_turn',{'turn_window':[1,2,3]}),
            ("As this land enters, you may pay 2 life. If you don't, it enters tapped.",'shock',{'optional_life_payment':2,'cost_kind':'entry cost'}),
            ("As this land enters, you may reveal a Goblin card from your hand. If you don't, this land enters tapped.",'reveal',{'predicate':'a Goblin card','requires_land':False}),
        ]
        for text,family,params in cases:
            with self.subTest(family=family):
                full=text+'\n{T}: Add {C}.'
                f=facts(row(1,full))['entry_condition']
                self.assertEqual(f['family'],family)
                for k,v in params.items():self.assertEqual(f['parameters'][k],v)
                self.assertEqual(f['original_rules_text'],full)
                self.assertEqual(f['evidence'][0]['text'],text)
                self.assertEqual(full[f['evidence'][0]['source_start']:f['evidence'][0]['source_end']],text)
                self.assertEqual(f['provenance'],dict(title_id=1,source_printing_id=1))
                self.assertEqual(f['actual_entry_state'],'not evaluated')
                self.assertFalse(f['conditions_evaluated'])

    def test_inverse_fast_and_starting_player_windows(self):
        fast=facts(row(1,'If you control two or more other lands, this land enters tapped.'))['entry_condition']
        self.assertEqual(fast['family'],'fast');self.assertEqual(fast['parameters']['maximum_other_lands'],1)
        early=facts(row(1,'During your first three turns of the game, this land enters tapped if you were the starting player.'))['entry_condition']
        self.assertEqual(early['parameters']['turn_window'],[1,2,3])
        self.assertTrue(early['parameters']['starting_player_required'])

    def test_multisentence_and_other_reviewed_variants(self):
        cases=[
            ('Hexproof\nThis land enters tapped. As it enters, choose a color.\n{T}: Add {C}.','always_tapped'),
            ("As this land enters, choose a basic land type. Then you may pay 2 life. If you don't, it enters tapped.\nThis land is the chosen type.",'shock'),
            ('As this land enters, you may reveal a Dragon card from your hand. This land enters tapped unless you revealed a Dragon card this way or you control a Dragon.\nAs this land enters, choose a color.','reveal'),
            ('As this land enters, you may reveal a Soldier card from your hand. This land enters tapped unless you revealed a Soldier card this way or you control a Soldier.','reveal'),
        ]
        for text,family in cases:self.assertEqual(facts(row(1,text))['entry_condition']['family'],family)
        r=row(1,"As The Black Gate enters, you may pay 3 life. If you don't, it enters tapped.")
        self.assertEqual(facts(r)['entry_condition']['family'],'unknown')
        r['card']['name']='The Black Gate'
        self.assertEqual(facts(r)['entry_condition']['parameters']['optional_life_payment'],3)

    def test_near_miss_other_permanents_and_nested_conditions(self):
        cases=['This land enters tapped unless you control three or more basic lands.',
               'Creatures you control enter tapped.',
               'If you control a Goblin, this land enters tapped unless you control a basic land.',
               'Whenever a creature dies, this land enters tapped.',
               '{T}: Target land gains "This land enters tapped."',
               'Choose one â€”\nThis land enters tapped.',
               'If you control a creature:\nThis land enters tapped.',
               "As this land enters, you may pay 2 life.\nIf you don't, it enters tapped.",
               'This land enters tapped. Extra unreviewed entry wording.',
               'This land enters tapped.\nThis land enters tapped unless you control a basic land.']
        for text in cases:
            with self.subTest(text=text):self.assertEqual(facts(row(1,text))['entry_condition']['family'],'unknown')

    def test_incomplete_linked_and_anomalous_sources_unknown(self):
        for kwargs in [dict(complete=False),dict(linked=True),dict(anomaly=1)]:
            self.assertEqual(facts(row(1,'This land enters tapped.',**kwargs))['entry_condition']['family'],'unknown')

    def test_basic_supertype_not_basic_subtype(self):
        land=row(1,'This land enters tapped unless you control a basic land.')
        nonbasic=row(2,subtypes=['Forest'])
        self.assertEqual(assess(land,[nonbasic])['outcome'],'insufficient_qualifying_cards')
        basic=row(3,basic=True)
        self.assertEqual(assess(land,[basic])['outcome'],'composition_support_present')
        nonland=row(4,basic=True,types=['Creature'])
        self.assertEqual(assess(land,[nonland])['outcome'],'insufficient_qualifying_cards')

    def test_basic_threshold_and_entering_copy_exclusion(self):
        land=row(1,'This land enters tapped unless you control two or more basic lands.',basic=True)
        one=row(2,basic=True)
        self.assertEqual(assess(land,[one])['outcome'],'insufficient_qualifying_cards')
        one['quantity']=2
        a=assess(land,[one]);self.assertEqual(a['qualifying_copies'],2)
        self.assertEqual(a['outcome'],'composition_support_present')

    def test_check_subtypes_not_names_or_colors(self):
        land=row(1,'This land enters tapped unless you control a Plains or an Island.')
        fake=row(2,'{T}: Add {W} or {U}.');fake['card']['name']='Plains'
        self.assertEqual(assess(land,[fake])['outcome'],'insufficient_qualifying_cards')
        dual=row(3,subtypes=['Plains','Island'],quantity=2)
        a=assess(land,[dual]);self.assertEqual(a['qualifying_copies'],2)
        self.assertEqual(len(a['qualifying_evidence']),1)
        self.assertEqual(a['outcome'],'composition_support_present')
        creature=row(4,types=['Creature'],subtypes=['Plains'])
        self.assertEqual(assess(land,[creature])['outcome'],'insufficient_qualifying_cards')

    def test_entering_copy_only_qualifier(self):
        land=row(1,'This land enters tapped unless you control a Plains.',subtypes=['Plains'])
        a=assess(land);self.assertEqual(a['qualifying_copies'],0)
        self.assertEqual(a['outcome'],'insufficient_qualifying_cards')
        land['quantity']=2
        self.assertEqual(assess(land)['qualifying_copies'],1)

    def test_reveal_predicate_is_not_assumed_land(self):
        land=row(1,"As this land enters, you may reveal a Goblin card from your hand. If you don't, this land enters tapped.")
        creature=row(2,types=['Creature'],subtypes=['Goblin'])
        self.assertEqual(assess(land,[creature])['outcome'],'composition_support_present')
        ordinary_land=row(3,subtypes=['Mountain'])
        self.assertEqual(assess(land,[ordinary_land])['outcome'],'insufficient_qualifying_cards')
        pair=row(4,"As this land enters, you may reveal a Plains or Island card from your hand. If you don't, this land enters tapped.")
        unusual=row(5,types=['Creature'],subtypes=['Plains','Island'])
        self.assertEqual(assess(pair,[unusual])['qualifying_copies'],1)

    def test_reveal_type_uncertainty_and_sufficient_known_support(self):
        land=row(1,"As this land enters, you may reveal a Goblin card from your hand. If you don't, this land enters tapped.")
        for uncertain in [row(2,'Changeling',types=['Creature']),
                          row(2,'This creature becomes a Goblin.',types=['Creature']),
                          row(2,'This card may enter as a copy of a creature.',types=['Creature']),
                          row(2,'Choose a creature type. Creature cards you own are the chosen type.',types=['Enchantment']),
                          row(2,'This creature is also a Goblin.',types=['Creature']),
                          row(2,types=['Creature'],subtypes=['Goblin'],linked=True),
                          row(2,types=['Creature'],subtypes=['Goblin'],complete=False)]:
            self.assertEqual(assess(land,[uncertain])['outcome'],'unknown')
            known=row(3,types=['Creature'],subtypes=['Goblin'])
            self.assertEqual(assess(land,[uncertain,known])['outcome'],'composition_support_present')

    def test_unresolved_main_outcomes(self):
        land=row(1,'This land enters tapped unless you control a Plains.')
        self.assertEqual(assess(land,missing=1)['outcome'],'unknown')
        self.assertEqual(assess(land,[row(2,subtypes=['Plains'])],missing=12)['outcome'],'composition_support_present')
        self.assertEqual(assess(land)['outcome'],'insufficient_qualifying_cards')

    def test_state_dependent_families_never_composition_evaluated(self):
        for text in ['This land enters tapped unless you control two or fewer other lands.',
                     'This land enters tapped unless you control two or more other lands.',
                     "This land enters tapped unless it's your first, second, or third turn of the game.",
                     "As this land enters, you may pay 2 life. If you don't, it enters tapped."]:
            a=assess(row(1,text),missing=30)
            self.assertEqual(a['outcome'],'not_composition_dependent')
            self.assertEqual(a['actual_entry_state'],'not evaluated')

    def test_report_counts_main_only_and_additive_fields(self):
        entering=row(1,'This land enters tapped unless you control a Plains.',quantity=2)
        side=row(2,subtypes=['Plains'],zone='sideboard',quantity=20)
        rows=[entering,side]
        bindings=SimpleNamespace(bind=lambda c:next(r['binding'] for r in rows if r['card'] is c))
        report=build_report(rows,[],bindings)
        self.assertEqual(report['mana_sources_version'],'mana-sources.3.2')
        self.assertEqual(report['entry_condition_summary']['family_copies'],{'check':2})
        self.assertEqual(report['entry_condition_summary']['composition_outcome_copies'],{'insufficient_qualifying_cards':2})
        self.assertEqual(report['land_facts'][0]['entry_condition']['composition']['actual_entry_state'],'not evaluated')
        self.assertEqual(report['entry_counts']['conditional_tapped'],2)
        self.assertEqual(len(report['unknown_lands']),1)
        self.assertEqual(report['sources_per_color']['W']['confirmed'],0)


    def test_nonapplicable_and_unknown_outcomes_reconcile(self):
        rows=[row(1,'This land enters tapped.',quantity=2),
              row(2,subtypes=['Forest'],basic=True,quantity=3),
              row(3,'Unreviewed ability.',quantity=4),
              row(4,'This land enters tapped unless you control a Plains.'),
              row(5,'This land enters tapped unless you control two or fewer other lands.')]
        bindings=SimpleNamespace(bind=lambda c:next(r['binding'] for r in rows if r['card'] is c))
        report=build_report(rows,[],bindings)
        outcomes=[f['entry_condition']['composition']['outcome'] for f in report['land_facts']]
        self.assertEqual(outcomes,['not_applicable','not_applicable','unknown',
                                   'insufficient_qualifying_cards','not_composition_dependent'])
        summary=report['entry_condition_summary']
        self.assertEqual(summary['assessment_scope_copies'],dict(conditional=2,not_applicable=5,unknown=4))
        self.assertEqual(sum(summary['assessment_scope_copies'].values()),report['confirmed_land_copies'])
        self.assertEqual(sum(summary['composition_outcome_copies'].values()),11)
        for f in report['land_facts']:
            self.assertEqual(f['entry_condition']['composition']['actual_entry_state'],'not evaluated')

    def test_report_pipeline_check_and_reveal_outcomes(self):
        import json
        import sqlite3
        from services.mana_source_report import deck_rows
        fixtures=[row(1,'This land enters tapped unless you control a Plains.'),
                  row(2,"As this land enters, you may reveal a Goblin card from your hand. If you don't, this land enters tapped."),
                  row(3,subtypes=['Plains'],basic=True),
                  row(4,types=['Creature'],subtypes=['Goblin'])]
        by_id={r['title_id']:r['binding'] for r in fixtures}
        bindings=SimpleNamespace(bind=lambda c:by_id[c['title_id']])
        con=sqlite3.connect(':memory:');self.addCleanup(con.close);con.row_factory=sqlite3.Row
        con.execute('CREATE TABLE cards(title_id INTEGER,name TEXT,types TEXT,rules_text TEXT,anomaly_count INTEGER,source_printing_id INTEGER,mana_cost TEXT,cmc INTEGER)')
        con.execute('CREATE TABLE printings(arena_id INTEGER,title_id INTEGER)')
        for r in fixtures:
            c=r['card']
            con.execute('INSERT INTO cards VALUES(?,?,?,?,?,?,?,?)',tuple(c[k] for k in
                        ['title_id','name','types','rules_text','anomaly_count','source_printing_id','mana_cost','cmc']))
            con.execute('INSERT INTO printings VALUES(?,?)',(r['arena_id'],r['title_id']))
        for qualifiers,expected in [([], 'insufficient_qualifying_cards'),
                                    ([3,4], 'composition_support_present')]:
            with self.subTest(expected=expected):
                text=json.dumps({'main':[{'cardId':i,'quantity':1} for i in [1,2]+qualifiers]})
                rows,missing=deck_rows(text,con,'arena-id-json')
                self.assertEqual(missing,[])
                report=build_report(rows,missing,bindings)
                conditionals=[f for f in report['land_facts'] if f['title_id'] in (1,2)]
                self.assertEqual([f['entry_condition']['family'] for f in conditionals],['check','reveal'])
                self.assertEqual([f['entry_condition']['composition']['outcome'] for f in conditionals],[expected,expected])
                summary=report['entry_condition_summary']
                self.assertEqual(summary['assessment_scope_copies']['conditional'],2)
                self.assertEqual(sum(summary['assessment_scope_copies'].values()),report['confirmed_land_copies'])
                self.assertEqual(sum(summary['composition_outcome_copies'].values()),report['confirmed_land_copies'])
