"""Handwritten M2 examples; no inventory-generated expected classifications."""
from contextlib import redirect_stdout
from fractions import Fraction
import io
import json
import os
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

from services.mana_sources import (mana_facts, entry_evidence, colored_pips,
                                  land_probability, probabilities, StructuralBindings, sources)
from services.mana_source_report import deck_rows, build_report


def example(name, text='', subtypes=(), linked=False, primary=1, types='Land', basic=False, complete=True, **extra):
    card=dict(title_id=1,name=name,rules_text=text,types=types,source_printing_id=101,anomaly_count=0)
    card.update(extra)
    binding=dict(source_printing_id=101,title_id=1,subtypes=list(subtypes),types=types.split(),
                 linked=linked,primary=primary,partners=[],raw_layout_code=9 if linked else 0,
                 basic=basic,entry_source_complete=complete,no_visible_abilities=not text)
    return mana_facts(card,binding)


class ManaSourceTests(unittest.TestCase):
    def test_empty_basic_and_typed_nonbasic(self):
        forest=example('Forest',subtypes=['Forest'],basic=True)
        self.assertEqual(forest['abilities'][0]['output'],['G'])
        self.assertEqual(forest['entry']['status'],'no_entry_clause')
        vista=example('Canopy Vista','This land enters tapped unless you control two or more basic lands.', ['Forest','Plains'])
        self.assertEqual([a['output'] for a in vista['abilities']],[['G'],['W']])
        self.assertEqual(vista['entry']['status'],'conditional_tapped')

    def test_fixed_dual_colorless_any_color(self):
        dual=example('Izzet Guildgate','{T}: Add {U} or {R}.')['abilities'][0]
        self.assertEqual(dual['output'],['U','R']);self.assertTrue(dual['alternatives'])
        self.assertEqual(example('Wastes','{T}: Add {C}.')['abilities'][0]['output'],['C'])
        any_=example('Command Bridge','{T}: Add one mana of any color.')['abilities'][0]
        self.assertTrue(any_['any_color']);self.assertEqual(any_['output'],[])

    def test_pain_and_restricted_remainders_verbatim(self):
        for text,rest in [('{T}: Add {W} or {U}. This land deals 1 damage to you.',' This land deals 1 damage to you.'),
                          ('{T}: Add one mana of any color. Spend this mana only to cast a creature spell.',' Spend this mana only to cast a creature spell.')]:
            a=example('Land',text)['abilities'][0]
            self.assertEqual(a['status'],'partial');self.assertEqual(a['remainder'],rest)

    def test_crossroads_and_modal_are_unknown(self):
        cross=example('Crossroads Village','This land enters tapped. As it enters, choose a color.\n{T}: Add one mana of the chosen color.')
        self.assertFalse(cross['abilities']);self.assertTrue(cross['unknowns'])
        self.assertEqual(cross['entry']['status'],'always_tapped')
        modal=example('Jwari Ruins','{T}: Add {U}.',linked=True,primary=0)
        self.assertTrue(modal['linked_or_modal_land_option']);self.assertFalse(modal['full_land_copy'])
        self.assertFalse(modal['abilities'])

    def test_no_inference_from_identity_cost_spend_or_quoted_add(self):
        for text in ['{U}, {T}: Draw a card.','Spend this mana only to cast a red spell.',
                     'This land has "{T}: Add {R}."','Whenever you add mana, draw a card.',
                     '{1}, {T}: Add {U}.','{T}: Add {U}{U}.','{T}: Add one mana of any type.',
                     '{T}: Add one mana of any color among permanents you control.']:
            f=example('Island',text,color_identity='WUBRG')
            self.assertFalse(f['abilities'],text);self.assertTrue(f['unknowns'])

    def test_known_and_unknown_abilities_coexist(self):
        f=example('Unreviewed costly land','{T}: Add {C}.\n{2}, {T}: Add one mana of any color.')
        self.assertEqual(len(f['abilities']),1);self.assertEqual(len(f['unknowns']),1)
        self.assertFalse(example('Anomaly','{T}: Add {G}.',anomaly_count=1)['abilities'])

    def test_entry_absence_and_verbatim_condition(self):
        text="As this land enters, you may reveal a Plains or Island card from your hand. If you don't, this land enters tapped."
        self.assertEqual(entry_evidence(text,'Port Town')['evidence'][0]['text'],text)
        self.assertEqual(entry_evidence(text,'Port Town')['status'],'conditional_tapped')
        self.assertEqual(entry_evidence('{T}: Add {G}.','Forest')['status'],'unknown')

    def test_probability_independent_sequential_draw_model(self):
        for seen,target in [(8,2),(9,2),(9,3),(10,3),(10,4),(11,4)]:
            distribution={0:Fraction(1)}
            for draw in range(seen):
                new={}
                for k,p in distribution.items():
                    for next_k,remaining in [(k+1,24-k),(k,36-(draw-k))]:
                        new[next_k]=new.get(next_k,0)+p*Fraction(remaining,60-draw)
                distribution=new
            self.assertEqual(land_probability(60,24,seen,target),sum(p for k,p in distribution.items() if k>=target))
        self.assertEqual(land_probability(60,0,8,2),0)
        self.assertEqual(land_probability(60,60,8,2),1)
        self.assertEqual(land_probability(60,24,8,9),0)
        self.assertEqual([x['probability'] for x in probabilities(60,24)['values']],
                         ['0.9099','0.9445','0.7887','0.8559','0.6318','0.7259'])
        self.assertTrue(all(x['status']=='unknown' for x in probabilities(60,23,False)['values']))

    def test_pip_rule_matches_existing_including_hybrid(self):
        from services.deck_evaluation import automatic_flags
        rows=[dict(zone='main',quantity=2,arena_id=1,title_id=1,basic=False,
                   card=dict(name='Spell',types='Instant',mana_cost='{W/U}{2/B}{R}{R}',rules_text='',cmc=5))]
        ours=colored_pips(rows)['counts']
        reference=automatic_flags(rows)['mana_balance']['measurements']['colored_symbol_mentions']
        self.assertEqual({k:v for k,v in ours.items() if v},reference)
        self.assertEqual(ours,dict(W=2,U=2,B=2,R=4,G=0))

    def test_unknown_report_counts_alternatives_once(self):
        from types import SimpleNamespace
        card=dict(title_id=1,name='Dual',types='Land',rules_text='{T}: Add {U} or {R}.\n{T}: Add {U}.\n{1}: Draw a card.')
        binding=dict(subtypes=[],linked=False,primary=1,partners=[])
        rows=[dict(card=card,zone='main',quantity=4,arena_id=101)]
        report=build_report(rows,[],SimpleNamespace(bind=lambda c:binding))
        self.assertEqual(report['sources_per_color']['U']['confirmed'],4)
        self.assertEqual(report['sources_per_color']['R']['confirmed'],4)
        self.assertEqual(report['confirmed_land_copies'],4)
        self.assertTrue(report['unknown_lands'])

    def test_default_normalize_output_unchanged(self):
        import workbench
        from mtgadb.model import Deck
        from services.exporter import DeckImportResult
        out=io.StringIO()
        with patch.object(workbench.canonical,'open_db') as db, patch.object(Path,'exists',return_value=True), \
             patch.object(Path,'read_text',return_value='Deck\n1 Forest'), \
             patch.object(workbench,'import_arena_deck',return_value=DeckImportResult(Deck())), \
             patch.object(workbench,'export_arena_deck',return_value='Deck\n1 Forest\n'), redirect_stdout(out):
            self.assertEqual(workbench.main(['normalize','deck.txt']),0)
        self.assertEqual(out.getvalue(),'Deck\n1 Forest\n')

    def test_portable_pip_fixtures_identical_to_existing_rule(self):
        from services.deck_evaluation import automatic_flags
        cases = [
            ([(2,'main','Instant','{W/U}{2/B}{R}{R}')],dict(W=2,U=2,B=2,R=4),0),
            ([(3,'main','Creature','{G}{G}'),(4,'sideboard','Instant','{U}')],dict(G=6),0),
            ([(2,'main','Land','{R}'),(1,'main','Instant','')],{},1),
            ([(2,'main','Creature','{B/P}{W/B}'),(1,'commander','Creature','{G}')],dict(B=4,W=2),0),
            ([(1,'main','','{U}'),(2,'main','Artifact','{3}'),(1,'main','Sorcery','{X}{C}{U}')],dict(U=1),0),
        ]
        for specs,expected,missing in cases:
            with self.subTest(specs=specs):
                rows=[dict(zone=z,quantity=q,arena_id=i,title_id=i,basic=False,
                           card=dict(name='Fixture',types=t,mana_cost=c,rules_text='',cmc=3))
                      for i,(q,z,t,c) in enumerate(specs,1)]
                ours=colored_pips(rows)
                reference=automatic_flags(rows)['mana_balance']['measurements']['colored_symbol_mentions']
                self.assertEqual({k:v for k,v in ours['counts'].items() if v},reference)
                self.assertEqual(ours['counts'],{k:expected.get(k,0) for k in 'WUBRG'})
                self.assertEqual(ours['missing_cost_copies'],missing)

    def test_optional_integration_unavailable_is_explicit_skip(self):
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaisesRegex(unittest.SkipTest,'not configured'):
                historical_config()
        with patch.dict(os.environ,{'MANA_SOURCES_INTEGRATION_CONFIG':'missing.json'}), \
             patch.object(Path,'is_file',return_value=False):
            with self.assertRaisesRegex(unittest.SkipTest,'unavailable'):
                historical_config()
        config=dict(database='missing.db',structural_store='missing.sqlite',decks=[])
        with patch.dict(os.environ,{'MANA_SOURCES_INTEGRATION_CONFIG':'config.json'}), \
             patch.object(Path,'is_file',side_effect=[True,False]), \
             patch.object(Path,'read_text',return_value=json.dumps(config)):
            with self.assertRaisesRegex(unittest.SkipTest,'unavailable'):
                historical_config()

    def test_all_eight_three_color_cases(self):
        cases={'Savage Lands':'BRG','Frontier Bivouac':'GUR','Mystic Monastery':'URW',
               'Nomad Outpost':'RWB','Opulent Palace':'BGU','Sandsteppe Citadel':'WBG',
               'Oscorp Industries':'UBR','Urban Retreat':'GWU'}
        for name,colors in cases.items():
            with self.subTest(name=name):
                line='{T}: Add {%s}, {%s}, or {%s}.' % tuple(colors)
                f=example(name,'This land enters tapped.\n'+line)
                a=f['abilities'][0]
                self.assertEqual(a['output'],list(colors));self.assertTrue(a['alternatives'])
                self.assertEqual(a['status'],'confirmed');self.assertFalse(a['any_color'])
                self.assertEqual(a['text'],line);self.assertEqual(f['entry']['status'],'always_tapped')

    def test_three_color_rejects_unsupported_shapes(self):
        for line in ['{T}: Add {W}{U}{B}.','{T}: Add {W}, {U}, and {B}.',
                     '{1}, {T}: Add {W}, {U}, or {B}.','{T}: Add {W}, {U}, or {X}.',
                     '{T}: Add {W}, {U}, or {B}. Spend this mana only on creatures.',
                     'Lands you control have "{T}: Add {W}, {U}, or {B}."',
                     '{T}: Add three mana in any combination of colors.']:
            with self.subTest(line=line):
                f=example('Fixture',line)
                self.assertFalse(f['abilities']);self.assertEqual(f['unknowns'][0]['text'],line)

    def test_supported_absence_and_conservative_unknown_entry(self):
        f=example('Fixture','{T}: Add {C}.')
        self.assertEqual(f['entry']['status'],'no_entry_clause')
        self.assertFalse(f['entry']['conditions_evaluated'])
        self.assertIn('not guaranteed untapped',f['entry']['absence_basis'])
        for kwargs in [dict(complete=False),dict(linked=True),dict(anomaly_count=1)]:
            self.assertEqual(example('Fixture','{T}: Add {C}.',**kwargs)['entry']['status'],'unknown')
        for text in ['', '{T}: Add {C}.\nIndestructible', '{T}: Add {C}. Spend this mana only on spells.']:
            self.assertEqual(example('Fixture',text)['entry']['status'],'unknown')
        self.assertEqual(example('Typed nonbasic',subtypes=['Forest'])['entry']['status'],'unknown')
        self.assertEqual(example('Basic',subtypes=['Forest'],basic=True,complete=False)['entry']['status'],'unknown')

    def test_unknown_precedence_text_and_provenance(self):
        lines=['This land enters tapped unless you spent mana to cast it.','{T}: Add {C}.',
               '{1}, {T}: Add {G}.','Additional ability.','Spend this mana only on spells.']
        text='\n'.join(lines)
        f=example('Fixture',text)
        self.assertEqual(f['source_rules_text'],text)
        self.assertEqual([u['text'] for u in f['unknowns']],[lines[i] for i in [0,2,3,4]])
        self.assertEqual([u['source_index'] for u in f['unknowns']],[1,3,4,5])
        self.assertEqual([u['kind'] for u in f['unknowns']],
                         ['entry_clause','possible_mana_unrecognized','other','possible_mana_unrecognized'])
        self.assertEqual(f['production_diagnostic'],'recognized_with_possible_mana_unknown')
        blocked=example('Fixture',text,linked=True)
        self.assertFalse(blocked['abilities'])
        self.assertEqual([u['text'] for u in blocked['unknowns']],lines)
        self.assertEqual([u['source_index'] for u in blocked['unknowns']],list(range(1,6)))
        self.assertEqual(blocked['unknowns'][0]['kind'],'entry_clause')
        self.assertEqual(blocked['source_rules_text'],text)
        other=example('Fixture','{T}: Add {C}.\nIndestructible')
        self.assertEqual(other['production_diagnostic'],'recognized_with_entry_or_other_unknowns')
        self.assertEqual(example('Fixture','Add a counter.')['production_diagnostic'],'no_recognized_production')

    def test_three_alternatives_count_each_source_copy_once(self):
        from types import SimpleNamespace
        card=dict(title_id=1,name='Fixture',types='Land',rules_text='{T}: Add {B}, {R}, or {G}.')
        binding=dict(subtypes=[],linked=False,primary=1,partners=[])
        report=build_report([dict(card=card,zone='main',quantity=2,arena_id=101)],[],
                            SimpleNamespace(bind=lambda c:binding))
        self.assertEqual(report['confirmed_land_copies'],2)
        for color in 'BRG':
            self.assertEqual(report['sources_per_color'][color]['confirmed'],2)
        self.assertEqual(report['any_color_sources']['confirmed'],0)

    def test_structural_binding_rejects_wrong_title(self):
        binding=object.__new__(StructuralBindings)
        binding.components={101:dict(GrpId=101,TitleId=2)}
        with self.assertRaisesRegex(ValueError,'identity mismatch'):
            binding.bind(dict(title_id=1,source_printing_id=101))


def historical_config():
    value=os.environ.get('MANA_SOURCES_INTEGRATION_CONFIG')
    if not value:
        raise unittest.SkipTest('optional historical integration not configured')
    path=Path(value)
    if not path.is_file():
        raise unittest.SkipTest('optional historical configuration unavailable')
    config=json.loads(path.read_text(encoding='utf-8-sig'))
    paths=[config['database'],config['structural_store']]+[d['input'] for d in config['decks']]
    if not all(Path(p).is_file() for p in paths):
        raise unittest.SkipTest('optional historical inputs unavailable')
    return config


class ManaSourceHistoricalIntegrationTests(unittest.TestCase):
    def test_configured_five_deck_pips(self):
        from services.deck_evaluation import automatic_flags
        from services.mana_sources import file_hash
        config=historical_config()
        self.assertEqual(len(config['decks']),5)
        with sources(config['database'],config['structural_store']) as (con,store,hashes):
            for d in config['decks']:
                with self.subTest(input=d['input']):
                    self.assertEqual(file_hash(d['input']),d['sha256'])
                    rows,missing=deck_rows(Path(d['input']).read_text(encoding='utf-8-sig'),con,d['format'])
                    self.assertEqual(sum(r['quantity'] for r in missing if r['zone']=='main'),d['unresolved_main_copies'])
                    reference=automatic_flags(rows)['mana_balance']['measurements']['colored_symbol_mentions']
                    ours=colored_pips(rows)['counts']
                    self.assertEqual({k:v for k,v in ours.items() if v},reference)
                    self.assertEqual(ours,d['pip_counts'])
