"""Opt-in M2 deck reporting; unresolved inputs remain visible and in deck size."""
import json
from pathlib import Path
import re

from services.exporter import import_arena_deck
from services.mana_conditions import composition_assessment, CONDITIONAL_FAMILIES
from services.mana_sources import (VERSION, StructuralBindings, sources, file_hash,
                                   mana_facts, colored_pips, probabilities)


def deck_rows(text, con, input_format):
    rows, unresolved = [], []
    def append(zone, pid, quantity, original):
        if type(quantity) is not int or quantity <= 0:
            raise ValueError('quantity must be a positive integer')
        card = con.execute('SELECT c.* FROM cards c JOIN printings p ON p.title_id=c.title_id '
                           'WHERE p.arena_id=?', (pid,)).fetchone() if pid else None
        if card is None:
            unresolved.append({'zone': zone, 'quantity': quantity, 'input': original,
                               'reason': 'unresolved_card_or_exact_printing'})
        else:
            rows.append({'zone': zone, 'quantity': quantity, 'arena_id': pid, 'card': dict(card),
                         'title_id': card['title_id'], 'basic': False})
    if input_format == 'arena-id-json':
        data = json.loads(text)
        if type(data) is not dict or set(data)-{'main','sideboard','commander','companions'} or 'main' not in data:
            raise ValueError('invalid zone object')
        if data.get('companions'):
            raise ValueError('companions unsupported')
        for zone in ('main','sideboard','commander'):
            entries = data.get(zone) or []
            if not isinstance(entries, list):
                raise ValueError('zone must be an array')
            for entry in entries:
                if not isinstance(entry, dict) or set(entry) != {'cardId','quantity'} or type(entry['cardId']) is not int or entry['cardId'] <= 0:
                    raise ValueError('invalid card entry')
                append(zone,entry['cardId'],entry['quantity'],entry)
    elif input_format == 'arena-text':
        zone = 'main'
        for line in text.splitlines():
            if not line.strip():
                continue
            if line.strip() in ('Deck','Sideboard','Commander'):
                zone = {'Deck':'main','Sideboard':'sideboard','Commander':'commander'}[line.strip()]
                continue
            match = re.match(r'^\s*([1-9][0-9]*)\s+\S',line)
            if not match:
                raise ValueError('invalid deck line: ' + line)
            parsed = import_arena_deck('Deck\n'+line, con)
            pid = next(iter(parsed.deck.main), None) if parsed.ok else None
            append(zone,pid,int(match[1]),line)
    else:
        raise ValueError('invalid input format')
    return rows, unresolved


def build_report(rows, unresolved, bindings):
    main = [r for r in rows if r['zone']=='main']
    missing = sum(r['quantity'] for r in unresolved if r['zone']=='main')
    size = sum(r['quantity'] for r in main)+missing
    sources_by_color = {color:{'confirmed':0,'partial_only':0} for color in 'WUBRGC'}
    any_color = {'confirmed':0,'partial_only':0}
    entries = {'always_tapped':0,'conditional_tapped':0,'no_entry_clause':0,'unknown':0}
    diagnostics = {k:0 for k in ('no_recognized_production','recognized_with_possible_mana_unknown',
                                 'recognized_with_entry_or_other_unknowns','recognized_without_unknowns')}
    unknown_kinds = {k:0 for k in ('entry_clause','possible_mana_unrecognized','other')}
    condition_families, composition_outcomes = {}, {}
    production_conditions = {k:0 for k in ('life_payment','additional_generic_mana','spending_restricted','damage')}
    assessment_scope = {'conditional':0, 'not_applicable':0, 'unknown':0}
    lands, options, facts, unknown = 0, 0, [], []
    for row in main:
        card=row['card']; binding=bindings.bind(card); f=mana_facts(card,binding); n=row['quantity']
        if f['linked_or_modal_land_option']:
            options+=n
        if not f['is_land'] and not f['linked_or_modal_land_option']:
            continue
        f['entry_condition']['composition'] = composition_assessment(f, row, main, missing, bindings)
        f.update(quantity=n,arena_id=row['arena_id']);facts.append(f)
        if f['full_land_copy']:
            lands+=n;entries[f['entry']['status']]+=n
            family = f['entry_condition']['family']
            outcome = f['entry_condition']['composition']['outcome']
            condition_families[family] = condition_families.get(family, 0) + n
            composition_outcomes[outcome] = composition_outcomes.get(outcome, 0) + n
            scope = ('conditional' if family in CONDITIONAL_FAMILIES else
                     'not_applicable' if outcome=='not_applicable' else 'unknown')
            assessment_scope[scope] += n
            production_conditions['life_payment'] += n * any(a.get('activation_cost',{}).get('life_payment',0)>0 for a in f['abilities'])
            production_conditions['additional_generic_mana'] += n * any(a.get('activation_cost',{}).get('generic_mana',0)>0 for a in f['abilities'])
            production_conditions['spending_restricted'] += n * any('spending_restriction' in a for a in f['abilities'])
            production_conditions['damage'] += n * any('damage_effect' in a for a in f['abilities'])
            diagnostics[f['production_diagnostic']]+=n
            for u in f['unknowns']:
                unknown_kinds[u['kind']]+=n
            for color in sources_by_color:
                statuses=[a['status'] for a in f['abilities'] if color in a['output']]
                if statuses:
                    sources_by_color[color]['confirmed' if 'confirmed' in statuses else 'partial_only']+=n
            statuses=[a['status'] for a in f['abilities'] if a['any_color']]
            if statuses:
                any_color['confirmed' if 'confirmed' in statuses else 'partial_only']+=n
        if f['unknowns']:
            unknown.append({'name':f['name'],'title_id':f['title_id'],'quantity':n,'unknowns':f['unknowns']})
    return {'mana_sources_version':VERSION,'main_deck_size':size,'confirmed_land_copies':lands,
            'land_count_complete':missing==0,'unresolved_main_copies':missing,
            'linked_or_modal_land_option_copies':options,
            'linked_option_note':'Modal/back land options are segregated; unreviewed layout codes are not interpreted. Nonprimary linked land faces do not count as full lands.',
            'sources_per_color':sources_by_color,'any_color_sources':any_color,
            'source_count_note':'Distinct copies per color, not mana amounts. Alternatives count toward each color; any-color sources are separate. Partial-only counts do not overlap confirmed counts for the same color.',
            'pip_demand':colored_pips(rows),'entry_counts':entries,'unknown_lands':unknown,
            'production_diagnostic_copies':diagnostics,'unknown_line_copy_counts':unknown_kinds,
            'diagnostic_note':'Possible mana is lexical triage, not production; other does not establish non-mana. no_entry_clause is not guaranteed untapped. Counts cover full main-deck land copies.',
            'unresolved_cards':unresolved,'land_facts':facts,
            'land_drop':probabilities(size,lands,complete=missing==0),
            'production_condition_copies':production_conditions,
            'production_condition_note':'Overlapping distinct full main-deck land copies, not mana amounts or affordability. Partial sources are not net available mana or reliable casting capacity.',
            'entry_condition_summary': {'family_copies':condition_families,
                'composition_outcome_copies':composition_outcomes,
                'assessment_scope_copies':assessment_scope,
                'scope':'full main-deck land copies', 'actual_entry_state':'not evaluated',
                'meaning':'Composition support is not actual condition satisfaction; legacy entry and unknown fields are retained.'}}


def report_file(deck, database, structural, input_format='arena-text'):
    raw=Path(deck).read_bytes()
    with sources(database,structural) as (con,store,provenance):
        rows,unresolved=deck_rows(raw.decode('utf-8-sig'),con,input_format)
        result=build_report(rows,unresolved,StructuralBindings(store))
    result['provenance']=provenance
    import hashlib
    result['input']={'path':str(Path(deck).resolve()),'sha256':hashlib.sha256(raw).hexdigest(),'format':input_format}
    return result


def command(args):
    result=report_file(args.deck,args.database,args.structural_store,args.input_format)
    print(json.dumps(result,indent=2,ensure_ascii=False,sort_keys=True))
    return 0
