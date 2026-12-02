"""M3.2 finite, reviewed production details; never evaluate affordability or entry.

Called only after M3.1 entry evidence and entry-family classification are fixed.
Original status and remainder are retained on every pre-existing ability.
"""
from copy import deepcopy

COST_HEADS = [{'text': '{1}, {T}: Add one mana of any color.',
  'output': [],
  'alternatives': False,
  'any_color': True,
  'life_payment': 0,
  'generic_mana': 1},
 {'text': '{T}, Pay 1 life: Add one mana of any color.',
  'output': [],
  'alternatives': False,
  'any_color': True,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {G}.',
  'output': ['G'],
  'alternatives': False,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {B}.',
  'output': ['B'],
  'alternatives': False,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {U}.',
  'output': ['U'],
  'alternatives': False,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {R}.',
  'output': ['R'],
  'alternatives': False,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {W}.',
  'output': ['W'],
  'alternatives': False,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{1}, {T}: Add {U}, {B}, or {R}.',
  'output': ['U', 'B', 'R'],
  'alternatives': True,
  'any_color': False,
  'life_payment': 0,
  'generic_mana': 1},
 {'text': '{T}, Pay 1 life: Add {U} or {R}.',
  'output': ['U', 'R'],
  'alternatives': True,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {B} or {G}.',
  'output': ['B', 'G'],
  'alternatives': True,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {W} or {B}.',
  'output': ['W', 'B'],
  'alternatives': True,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {R} or {W}.',
  'output': ['R', 'W'],
  'alternatives': True,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {G} or {U}.',
  'output': ['G', 'U'],
  'alternatives': True,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0},
 {'text': '{T}, Pay 1 life: Add {B} or {R}.',
  'output': ['B', 'R'],
  'alternatives': True,
  'any_color': False,
  'life_payment': 1,
  'generic_mana': 0}]

RESTRICTIONS = [{'text': 'Spend this mana only to cast a creature spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'spell_type', 'card_types_all': ['Creature']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast an artifact spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'spell_type', 'card_types_all': ['Artifact']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a legendary spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'supertype', 'supertypes_all': ['Legendary']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Sliver spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'creature_type', 'subtypes_any': ['Sliver']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Mount spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'creature_type', 'subtypes_any': ['Mount']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Vampire spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'creature_type', 'subtypes_any': ['Vampire']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Dragon creature spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'creature_type',
                              'card_types_all': ['Creature'],
                              'subtypes_any': ['Dragon']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast Phyrexian creature spells.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'creature_type',
                              'card_types_all': ['Creature'],
                              'subtypes_any': ['Phyrexian']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Pilot or Vehicle spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'subtype_alternatives', 'subtypes_any': ['Pilot', 'Vehicle']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Lesson or Shrine spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'named_spell_categories', 'subtypes_any': ['Lesson', 'Shrine']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Dragon spell or an Omen spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'named_spell_categories', 'subtypes_any': ['Dragon', 'Omen']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Ninja or Turtle spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'creature_type', 'subtypes_any': ['Ninja', 'Turtle']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast an instant or sorcery spell.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'spell_type', 'card_types_any': ['Instant', 'Sorcery']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast artifact spells or activate abilities of artifacts.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'spell_type', 'card_types_all': ['Artifact']}},
               {'action': 'activate_ability',
                'source_predicate': {'category': 'spell_type', 'card_types_all': ['Artifact']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast an Ally spell or activate an ability of an Ally source.',
  'purposes': [{'action': 'cast_spell', 'predicate': {'category': 'creature_type', 'subtypes_any': ['Ally']}},
               {'action': 'activate_ability',
                'source_predicate': {'category': 'creature_type', 'subtypes_any': ['Ally']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Hero spell or to activate an ability of a Hero source.',
  'purposes': [{'action': 'cast_spell', 'predicate': {'category': 'creature_type', 'subtypes_any': ['Hero']}},
               {'action': 'activate_ability',
                'source_predicate': {'category': 'creature_type', 'subtypes_any': ['Hero']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Villain spell or to activate an ability of a Villain source.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'creature_type', 'subtypes_any': ['Villain']}},
               {'action': 'activate_ability',
                'source_predicate': {'category': 'creature_type', 'subtypes_any': ['Villain']}}],
  'purpose_operator': 'or'},
 {'text': 'Spend this mana only to cast a Cleric, Rogue, Warrior, or Wizard spell or to activate an ability '
          'of a Cleric, Rogue, Warrior, or Wizard.',
  'purposes': [{'action': 'cast_spell',
                'predicate': {'category': 'creature_type',
                              'subtypes_any': ['Cleric', 'Rogue', 'Warrior', 'Wizard']}},
               {'action': 'activate_ability',
                'source_predicate': {'category': 'creature_type',
                                     'subtypes_any': ['Cleric', 'Rogue', 'Warrior', 'Wizard']}}],
  'purpose_operator': 'or'}]

DAMAGE = [{'text': 'This land deals 1 damage to you.', 'amount': 1, 'recipient': 'you'},
 {'text': 'This land deals 3 damage to you.', 'amount': 3, 'recipient': 'you'}]



def _prefix(text, literal):
    return text == literal or text.startswith(literal + ' ')


def _cost(text, life=0, generic=0):
    return dict(text=text, tap=True, generic_mana=generic, life_payment=life,
                affordability_evaluated=False)


def _details(ability, fact, index, activation=None):
    remainder = ability['remainder']
    structured = {}
    for key, templates in [('spending_restriction', RESTRICTIONS), ('damage_effect', DAMAGE)]:
        for template in templates:
            literal = ' ' + template['text']
            if _prefix(remainder, literal):
                structured[key] = dict(deepcopy(template), evaluated=False)
                remainder = remainder[len(literal):]
                break
        if structured:
            break  # Additional material remains unresolved, including compound clauses.
    if activation is None and not structured:
        return False
    ability.update(structured)
    ability['activation_cost'] = activation or _cost('{T}')
    ability['unresolved_remainder'] = remainder
    ability['source_provenance'] = dict(title_id=fact['title_id'],
        source_printing_id=fact['binding'].get('source_printing_id'), source_index=index)
    return True


def _standalone(fact, index):
    lines = fact['source_rules_text'].splitlines()
    before = '\n'.join(lines[:index-1])
    if before.count(chr(34)) % 2 or before.count(chr(0x201c)) != before.count(chr(0x201d)):
        return False
    previous = lines[index-2].rstrip() if index > 1 else ''
    return not previous.endswith((':', 'have', 'gain', 'gains'))


def enrich_production(fact):
    """Add approved partial outputs/details without revisiting entry classification."""
    if (not fact['is_land'] or fact['binding'].get('linked')
            or any(u['reason'] in ('canonical_anomaly', 'linked_or_modal_face') for u in fact['unknowns'])):
        return fact
    indexes = {}
    for index, line in enumerate(fact['source_rules_text'].splitlines(), 1):
        indexes.setdefault(line, []).append(index)
    for ability in fact['abilities']:
        if ability['status']!='partial':
            continue
        positions = indexes.get(ability['text'], [])
        if positions:
            _details(ability, fact, positions.pop(0))
    retained = []
    for unknown in fact['unknowns']:
        line = unknown['text']
        template = next((t for t in COST_HEADS if _prefix(line, t['text'])), None)
        if (unknown['reason']!='outside_M2_exact_mana_shapes' or template is None
                or not _standalone(fact, unknown['source_index'])):
            retained.append(unknown)
            continue
        remainder = line[len(template['text']):]
        ability = dict(status='partial', output=list(template['output']),
            alternatives=template['alternatives'], any_color=template['any_color'],
            text=line, basis='exact reviewed costly activation clause; affordability not evaluated',
            remainder=remainder)
        activation = _cost(template['text'].split(': Add ', 1)[0],
                           life=template['life_payment'], generic=template['generic_mana'])
        _details(ability, fact, unknown['source_index'], activation)
        fact['abilities'].append(ability)
        if ability['unresolved_remainder']:
            retained.append(dict(unknown, unresolved_remainder=ability['unresolved_remainder']))
    fact['unknowns'] = retained
    fact['production_diagnostic'] = (
        'no_recognized_production' if not fact['abilities'] else
        'recognized_with_possible_mana_unknown' if any(u['kind']=='possible_mana_unrecognized' for u in retained) else
        'recognized_with_entry_or_other_unknowns' if retained else 'recognized_without_unknowns')
    return fact
