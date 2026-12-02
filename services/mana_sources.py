"""M2 literal mana facts, independent of recognition, eligibility and scoring."""
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import json
from math import comb
from pathlib import Path
import re
import sqlite3

VERSION = "mana-sources.3.2"
BASIC_OUTPUTS = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}
ASSUMPTIONS = ["random order", "no mulligans", "no extra draws",
               "no Arena BO1 hand smoothing", "land count from type lines",
               "linked back-face land options are not full land copies"]


def file_hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@contextmanager
def sources(database, structural):
    """Hash both immutable inputs, use query-only connections, verify on exit."""
    paths = [Path(p).resolve(strict=True) for p in (database, structural)]
    evidence = {key: {'path': str(p), 'sha256_before': file_hash(p)}
                for key, p in zip(('database', 'structural'), paths)}
    connections = []
    try:
        for p in paths:
            con = sqlite3.connect(p.as_uri() + '?mode=ro', uri=True)
            connections.append(con)
            con.row_factory = sqlite3.Row
            con.execute('PRAGMA query_only=ON')
            if con.execute('PRAGMA query_only').fetchone()[0] != 1:
                raise ValueError('read-only enforcement failed')
        yield (*connections, evidence)
    finally:
        for con in connections:
            con.close()
        for record in evidence.values():
            record['sha256_after'] = file_hash(record['path'])
            if record['sha256_after'] != record['sha256_before']:
                raise ValueError('source changed during read: ' + record['path'])


class StructuralBindings:
    """Exact source-printing / TitleId binding; subtype labels from raw enums."""
    def __init__(self, con):
        self.components = {r['grp_id']: json.loads(r['facts_json'])['source']
                           for r in con.execute('SELECT * FROM components')}
        locs = {}
        enums = []
        for row in con.execute("SELECT table_name,raw_json FROM source_records "
                               "WHERE table_name IN ('Enums','Localizations_enUS')"):
            value = json.loads(row['raw_json'])
            if row['table_name'] == 'Enums':
                enums.append(value)
            elif value['Formatted'] == 1:
                locs[value['LocId']] = value['Loc']
        self.enums = {(e['Type'], str(e['Value'])): locs.get(e['LocId']) for e in enums}

    def labels(self, raw, field, enum):
        tokens = [t.strip() for t in str(raw.get(field) or '').split(',') if t.strip()]
        labels = [self.enums.get((enum, t)) for t in tokens]
        if any(x is None for x in labels):
            raise ValueError('unresolved structural enum: ' + field)
        return labels

    def bind(self, card):
        pid = card.get('source_printing_id')
        raw = self.components.get(pid)
        if raw is None or raw['GrpId'] != pid or raw['TitleId'] != card['title_id']:
            raise ValueError('structural identity mismatch: ' + str(card['title_id']))
        subtypes = self.labels(raw, 'Subtypes', 'SubType')
        types = self.labels(raw, 'Types', 'CardType')
        if ('Land' in types) != ('Land' in (card.get('types') or '').split()):
            raise ValueError('canonical/structural land type mismatch')
        partners = []
        for token in str(raw.get('LinkedFaceGrpIds') or '').split(','):
            if not token.strip():
                continue
            partner = self.components.get(int(token)) if token.isdigit() else None
            partners.append({'grp_id': token, 'land': None if partner is None else
                             'Land' in self.labels(partner, 'Types', 'CardType')})
        return {'source_printing_id': pid, 'title_id': raw['TitleId'],
                'subtypes': subtypes, 'types': types, 'primary': raw.get('IsPrimaryCard'),
                'basic': 'Basic' in self.labels(raw, 'Supertypes', 'SuperType'),
                'no_visible_abilities': raw.get('AbilityIds') == '',
                'entry_source_complete': all(k in raw for k in (
                    'AbilityIds', 'HiddenAbilityIds', 'Types', 'Subtypes', 'Supertypes',
                    'LinkedFaceType', 'LinkedFaceGrpIds', 'IsPrimaryCard'))
                    and raw['HiddenAbilityIds'] == '' and raw['IsPrimaryCard'] == 1
                    and isinstance(card.get('rules_text'), str),
                'linked': bool(raw.get('LinkedFaceType') or raw.get('LinkedFaceGrpIds')),
                'raw_layout_code': raw.get('LinkedFaceType'), 'partners': partners}


def entry_evidence(text, name):
    """Capture self-entry text; absence never establishes untapped entry."""
    rows = []
    for line in text.splitlines():
        normalized = line.replace(name, 'This land') if name else line
        if not re.search(r'(?:this land|it) enters(?: the battlefield)? tapped', normalized, re.I):
            continue
        if re.match(r'^This land enters(?: the battlefield)? tapped\.', normalized):
            kind = 'always_tapped'
        elif re.search(r'\b(?:unless|if|may)\b', normalized, re.I):
            kind = 'conditional_tapped'
        else:
            kind = 'unknown'
        rows.append({'status': kind, 'text': line})
    kinds = {r['status'] for r in rows}
    status = next(iter(kinds)) if len(kinds) == 1 else 'unknown'
    return {'status': status, 'evidence': rows, 'conditions_evaluated': False}


def _diagnostics(result):
    """Lexical triage only; preserve source text and never create production."""
    captured = {e['text'] for e in result['entry']['evidence']}
    rows = []
    for unknown in result['unknowns']:
        # M2 retained blocked cards as one whole-text unknown. Keep that original
        # text in source_rules_text and expose each line with its source index.
        parts = ([unknown['text']] if 'source_index' in unknown else
                 unknown['text'].splitlines() or [''])
        for index, text in enumerate(parts, 1):
            kind = ('entry_clause' if text in captured else
                    'possible_mana_unrecognized' if re.search(r'\b(?:add|mana)\b', text, re.I) else 'other')
            rows.append(dict(unknown, text=text, source_index=unknown.get('source_index', index), kind=kind))
    result['unknowns'] = rows
    result['production_diagnostic'] = (
        'no_recognized_production' if not result['abilities'] else
        'recognized_with_possible_mana_unknown' if any(u['kind']=='possible_mana_unrecognized' for u in rows) else
        'recognized_with_entry_or_other_unknowns' if rows else 'recognized_without_unknowns')
    from services.mana_conditions import entry_condition
    result['entry_condition'] = entry_condition(result)
    # Freeze M3.1 entry semantics before adding production details or partial outputs.
    from services.mana_production_restrictions import enrich_production
    return enrich_production(result)


def mana_facts(card, binding):
    """Preserve each unknown ability alongside recognized alternatives."""
    text = card.get('rules_text') or ''
    land = 'Land' in (card.get('types') or '').split()
    option = bool(binding['linked'] and (land or any(p['land'] for p in binding['partners'])))
    result = {'title_id': card['title_id'], 'name': card['name'], 'is_land': land,
              'source_rules_text': text,
              'binding': binding, 'linked_or_modal_land_option': option,
              'full_land_copy': land and not (binding['linked'] and binding['primary'] != 1),
              'entry': entry_evidence(text, card['name']), 'abilities': [], 'unknowns': []}
    if not land:
        if option:
            result['unknowns'].append({'reason': 'linked_or_modal_land_option_not_full_land', 'text': text})
        return _diagnostics(result)
    if card.get('anomaly_count') or binding['linked'] or re.search(r'^Choose (?:one|two|one or more)\b', text, re.M):
        result['unknowns'].append({'reason': 'canonical_anomaly' if card.get('anomaly_count') else
                                  'linked_or_modal_face', 'text': text})
        result['entry'] = {'status': 'unknown', 'evidence': result['entry']['evidence'], 'conditions_evaluated': False}
        return _diagnostics(result)
    for subtype in binding['subtypes']:
        if subtype in BASIC_OUTPUTS:
            result['abilities'].append({'status': 'confirmed', 'output': [BASIC_OUTPUTS[subtype]],
                                        'alternatives': False, 'any_color': False, 'text': subtype,
                                        'basis': 'exact structural SubType enum; intrinsic production', 'remainder': ''})
    single = r'\{([WUBRGC])\}'
    pattern = re.compile(r'^\{T\}: Add (' + single + r'(?: or ' + single + r')?|one mana of any color)\.')
    three = re.compile(r'^\{T\}: Add \{[WUBRGC]\}, \{[WUBRGC]\}, or \{[WUBRGC]\}\.$')
    for index, line in enumerate(text.splitlines(), 1):
        if three.fullmatch(line):
            result['abilities'].append({'status': 'confirmed', 'output': re.findall(r'\{([WUBRGC])\}', line),
                'alternatives': True, 'any_color': False, 'text': line,
                'basis': 'exact tap-only three-alternative output clause', 'remainder': ''})
            continue
        match = pattern.match(line)
        if match:
            remainder = line[match.end():]
            result['abilities'].append({'status': 'partial' if remainder else 'confirmed',
                'output': re.findall(r'\{([WUBRGC])\}', match[1]),
                'alternatives': ' or ' in match[1], 'any_color': match[1] == 'one mana of any color',
                'text': line, 'basis': 'exact tap-only output clause', 'remainder': remainder})
        else:
            result['unknowns'].append({'reason': 'outside_M2_exact_mana_shapes', 'text': line, 'source_index': index})
    if not result['abilities'] and not result['unknowns']:
        result['unknowns'].append({'reason': 'no_text_or_intrinsic_production', 'text': text})
    if (not result['entry']['evidence'] and binding.get('entry_source_complete')
            and result['abilities'] and not result['unknowns']
            and all(a['status']=='confirmed' for a in result['abilities'])
            and (text.strip() or (binding.get('basic') and binding.get('no_visible_abilities')))):
        result['entry']['status'] = 'no_entry_clause'
        result['entry']['absence_basis'] = 'complete bound structure and fully recognized text, or empty-text basic with no visible abilities; not guaranteed untapped'
    return _diagnostics(result)


def colored_pips(rows):
    """deck_evaluation.automatic_flags rule, isolated from its unrelated flags."""
    counts = {color: 0 for color in 'WUBRG'}
    missing = 0
    for row in rows:
        card = row['card']
        if row['zone'] != 'main' or not card.get('types') or 'Land' in card['types'].split():
            continue
        if not card.get('mana_cost'):
            missing += row['quantity']
        for token in re.findall(r'\{([^{}]+)\}', card.get('mana_cost') or ''):
            for color in set(token.split('/')) & set('WUBRG'):
                counts[color] += row['quantity']
    return {'counts': counts, 'missing_cost_copies': missing,
            'basis': 'deck_evaluation.automatic_flags; each hybrid color counted; main nonlands only'}


def land_probability(size, lands, seen, target):
    if any(type(x) is not int for x in (size, lands, seen, target)) or not (0 <= lands <= size and 0 <= seen <= size and target >= 0):
        raise ValueError('invalid hypergeometric population')
    return Fraction(sum(comb(lands, k) * comb(size-lands, seen-k)
                        for k in range(max(target, seen-(size-lands)), min(lands, seen)+1)), comb(size, seen))


def probabilities(size, lands, complete=True):
    rows = []
    for turn in (2, 3, 4):
        for mode, seen in (('play', 7+turn-1), ('draw', 7+turn)):
            if not complete or seen > size:
                rows.append({'turn': turn, 'mode': mode, 'cards_seen': seen, 'status': 'unknown',
                             'reason': 'unresolved deck population' if not complete else 'cards seen exceeds deck size'})
                continue
            value = land_probability(size, lands, seen, turn)
            rows.append({'turn': turn, 'mode': mode, 'cards_seen': seen, 'status': 'computed',
                         'exact': str(value), 'probability': format(float(value), '.4f')})
    return {'assumptions': ASSUMPTIONS, 'values': rows}
