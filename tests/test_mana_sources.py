"""Handwritten M2 examples; no inventory-generated expected classifications."""
from contextlib import redirect_stdout
from fractions import Fraction
import io
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

from services.mana_sources import (mana_facts, entry_evidence, colored_pips,
                                  land_probability, probabilities, StructuralBindings, sources)
from services.mana_source_report import deck_rows, build_report


def example(name, text='', subtypes=(), linked=False, primary=1, types='Land', **extra):
    card=dict(title_id=1,name=name,rules_text=text,types=types,source_printing_id=101,anomaly_count=0)
    card.update(extra)
    binding=dict(source_printing_id=101,title_id=1,subtypes=list(subtypes),types=types.split(),
                 linked=linked,primary=primary,partners=[],raw_layout_code=9 if linked else 0)
    return mana_facts(card,binding)


class ManaSourceTests(unittest.TestCase):
    def test_empty_basic_and_typed_nonbasic(self):
        forest=example('Forest',subtypes=['Forest'])
        self.assertEqual(forest['abilities'][0]['output'],['G'])
        self.assertEqual(forest['entry']['status'],'unknown')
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
        f=example('White Lotus Hideout','{T}: Add {C}.\n{1}, {T}: Add one mana of any color.')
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

    def test_frozen_deck_pips_identical_to_existing_rule(self):
        from services.deck_evaluation import automatic_flags
        root=Path('C:/MTG-Source-Preservation')
        db=root/'candidates/2026-10-24-r1/canonical-candidate.db'
        st=root/'structural-facts/run15-20261102T174626Z/structural-facts-v1.sqlite'
        if not db.exists() or not st.exists():
            self.skipTest('preserved external sources unavailable')
        with sources(db,st) as (con,store,hashes):
            for slug in ['dragon-love','earth-danger','crimson-forest']:
                e=json.loads((root/'reviews/opportunity-recs-1'/f'{slug}.execution.json').read_text())
                path=Path(e['argv'][e['argv'].index('review-deck')+1])
                fmt=e['argv'][e['argv'].index('--input-format')+1]
                rows,missing=deck_rows(path.read_text(encoding='utf-8-sig'),con,fmt)
                self.assertFalse(missing)
                expected=automatic_flags(rows)['mana_balance']['measurements']['colored_symbol_mentions']
                self.assertEqual({k:v for k,v in colored_pips(rows)['counts'].items() if v},expected)
            for name,marker in [('MTG_Peer_Review_Pawns_Research_2026-11-24.md','## Appendix A:'),
                                ('MTG_Rakdos_Revision_Provenance_and_Event_Ledger_2026-11-24.md','### 1.3 Revised list')]:
                path=Path('C:/Users/User/Downloads')/name
                text=path.read_text(encoding='utf-8-sig').split(marker,1)[1].split('```',2)[1]
                rows,missing=deck_rows(text,con,'arena-text')
                expected=automatic_flags(rows)['mana_balance']['measurements']['colored_symbol_mentions']
                self.assertEqual({k:v for k,v in colored_pips(rows)['counts'].items() if v},expected)

    def test_structural_binding_rejects_wrong_title(self):
        binding=object.__new__(StructuralBindings)
        binding.components={101:dict(GrpId=101,TitleId=2)}
        with self.assertRaisesRegex(ValueError,'identity mismatch'):
            binding.bind(dict(title_id=1,source_printing_id=101))
