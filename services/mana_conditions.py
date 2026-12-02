"""M3.1 exact entry templates and conservative deck-composition evidence.

No battlefield state, payment, hand, turn or actual entry outcome is evaluated.
The finite literal catalog was reviewed against complete preserved rules text.
"""
import re

TEMPLATES = [{'family': 'always_tapped', 'text': 'This land enters tapped.', 'parameters': {}},
 {'family': 'always_tapped',
  'text': 'This land enters tapped. As it enters, choose a color.',
  'parameters': {}},
 {'family': 'always_tapped',
  'text': 'This land enters tapped. As it enters, choose a color other than red.',
  'parameters': {}},
 {'family': 'always_tapped',
  'text': 'This land enters tapped. As it enters, choose a color other than green.',
  'parameters': {}},
 {'family': 'always_tapped',
  'text': 'This land enters tapped. As it enters, choose a color other than white.',
  'parameters': {}},
 {'family': 'always_tapped',
  'text': 'This land enters tapped. As it enters, choose a color other than blue.',
  'parameters': {}},
 {'family': 'always_tapped',
  'text': 'This land enters tapped. As it enters, choose a color other than black.',
  'parameters': {}},
 {'family': 'basic_count',
  'text': 'This land enters tapped unless you control two or more basic lands.',
  'parameters': {'minimum': 2, 'supertype': 'Basic', 'card_type': 'Land'}},
 {'family': 'basic_count',
  'text': 'This land enters tapped unless you control a basic land.',
  'parameters': {'minimum': 1, 'supertype': 'Basic', 'card_type': 'Land'}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Swamp or a Mountain.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Swamp', 'Mountain']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Mountain or a Forest.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Mountain', 'Forest']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Plains or an Island.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Plains', 'Island']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control an Island or a Swamp.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Island', 'Swamp']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Forest or a Plains.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Forest', 'Plains']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Plains or a Swamp.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Plains', 'Swamp']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Mountain or a Plains.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Mountain', 'Plains']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Swamp or a Forest.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Swamp', 'Forest']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control an Island or a Mountain.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Island', 'Mountain']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Forest or an Island.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Forest', 'Island']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Plains.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Plains']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Mountain.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Mountain']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Forest.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Forest']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control a Swamp.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Swamp']}},
 {'family': 'check',
  'text': 'This land enters tapped unless you control an Island.',
  'parameters': {'minimum': 1, 'land_subtypes': ['Island']}},
 {'family': 'fast',
  'text': 'This land enters tapped unless you control two or fewer other lands.',
  'parameters': {'maximum_other_lands': 2}},
 {'family': 'fast',
  'text': 'If you control two or more other lands, this land enters tapped.',
  'parameters': {'maximum_other_lands': 1, 'tapped_when_other_lands_at_least': 2}},
 {'family': 'slow',
  'text': 'This land enters tapped unless you control two or more other lands.',
  'parameters': {'minimum_other_lands': 2}},
 {'family': 'early_turn',
  'text': 'During your first three turns of the game, this land enters tapped if you were the starting '
          'player.',
  'parameters': {'turn_window': [1, 2, 3],
                 'starting_player_required': True,
                 'clause_applies': 'within window'}},
 {'family': 'early_turn',
  'text': "This land enters tapped unless it's your first, second, or third turn of the game.",
  'parameters': {'turn_window': [1, 2, 3], 'clause_applies': 'unless within window'}},
 {'family': 'shock',
  'text': "As this land enters, you may pay 2 life. If you don't, it enters tapped.",
  'parameters': {'optional_life_payment': 2, 'cost_kind': 'entry cost'}},
 {'family': 'shock',
  'text': "As this land enters, choose a basic land type. Then you may pay 2 life. If you don't, it enters "
          'tapped.',
  'parameters': {'optional_life_payment': 2,
                 'cost_kind': 'entry cost',
                 'additional_choice': 'basic land type'}},
 {'family': 'shock',
  'text': "As The Black Gate enters, you may pay 3 life. If you don't, it enters tapped.",
  'parameters': {'optional_life_payment': 3, 'cost_kind': 'entry cost', 'self_name': 'The Black Gate'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Swamp or Mountain card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Swamp or Mountain card',
                 'subtypes': ['Swamp', 'Mountain'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Mountain or Forest card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Mountain or Forest card',
                 'subtypes': ['Mountain', 'Forest'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Plains or Island card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Plains or Island card',
                 'subtypes': ['Plains', 'Island'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal an Island or Swamp card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'an Island or Swamp card',
                 'subtypes': ['Island', 'Swamp'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Forest or Plains card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Forest or Plains card',
                 'subtypes': ['Forest', 'Plains'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Plains or Swamp card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Plains or Swamp card',
                 'subtypes': ['Plains', 'Swamp'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Mountain or Plains card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Mountain or Plains card',
                 'subtypes': ['Mountain', 'Plains'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Swamp or Forest card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Swamp or Forest card',
                 'subtypes': ['Swamp', 'Forest'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal an Island or Mountain card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'an Island or Mountain card',
                 'subtypes': ['Island', 'Mountain'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Forest or Island card from your hand. If you don't, this "
          'land enters tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Forest or Island card',
                 'subtypes': ['Forest', 'Island'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': "As this land enters, you may reveal a Goblin card from your hand. If you don't, this land enters "
          'tapped.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Goblin card',
                 'subtypes': ['Goblin'],
                 'requires_land': False,
                 'alternative': 'reveal from hand'}},
 {'family': 'reveal',
  'text': 'As this land enters, you may reveal a Dragon card from your hand. This land enters tapped unless '
          'you revealed a Dragon card this way or you control a Dragon.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Dragon card',
                 'subtypes': ['Dragon'],
                 'requires_land': False,
                 'alternative': 'reveal from hand or control a Dragon'}},
 {'family': 'reveal',
  'text': 'As this land enters, you may reveal a Soldier card from your hand. This land enters tapped unless '
          'you revealed a Soldier card this way or you control a Soldier.',
  'parameters': {'minimum': 1,
                 'predicate': 'a Soldier card',
                 'subtypes': ['Soldier'],
                 'requires_land': False,
                 'alternative': 'reveal from hand or control a Soldier'}}]


# These are the only reviewed keyword prefixes before an entry clause.
PREFIXES = ('', 'Hexproof\n', 'Hideaway 4\n')
CONDITIONAL_FAMILIES = {'basic_count', 'check', 'fast', 'slow', 'early_turn', 'shock', 'reveal'}
NON_COMPOSITION = {'fast', 'slow', 'early_turn', 'shock'}


def entry_condition(fact):
    text = fact['source_rules_text']
    binding = fact['binding']
    result = dict(family='unknown', parameters={}, evidence=[],
                  original_rules_text=text,
                  provenance={k: binding.get(k) for k in ('source_printing_id', 'title_id')},
                  actual_entry_state='not evaluated', conditions_evaluated=False)
    if (not fact['is_land'] or binding.get('linked')
            or not binding.get('entry_source_complete')
            or any(u['reason']=='canonical_anomaly' for u in fact['unknowns'])):
        result['reason'] = 'incomplete, linked, nonland or anomalous evidence'
        return result
    matches = []
    # Match whole multi-sentence clauses against the complete rules text.
    # No free-form prefix may turn a nested or granted ability into self-entry.
    for template in TEMPLATES:
        clause = template['text']
        if template['parameters'].get('self_name', fact['name']) != fact['name']:
            continue
        for prefix in PREFIXES:
            start = prefix + clause
            if text != start and not text.startswith(start + '\n'):
                continue
            tail = text[len(start):]
            subject = r'(?:this land|it|' + re.escape(fact['name']) + ')'
            if re.search(subject + r' enters(?: the battlefield)? tapped', tail, re.I):
                continue
            matches.append((template, len(prefix), len(start)))
    if len(matches) != 1:
        result['reason'] = ('no supported explicit entry clause' if fact['entry']['status']=='no_entry_clause'
                            else 'complete rules text does not match one reviewed entry template')
        return result
    template, start, end = matches[0]
    result.update(family=template['family'], parameters=dict(template['parameters']),
                  evidence=[dict(text=text[start:end], source_start=start, source_end=end)])
    return result


def _qualifies(card, binding, family, parameters):
    """Return True/False only for reliable structural characteristics; else None."""
    if (card.get('anomaly_count') or binding.get('linked')
            or not binding.get('entry_source_complete')
            or not isinstance(card.get('rules_text'), str)):
        return None
    text = card['rules_text']
    # These lexical flags withhold an answer; they do not implement type changes.
    # A clear printed match can still be uncertain when characteristics can change.
    if re.search(r'changeling|every creature type|all creature types|\b(?:becomes?|copy|copies|types?|subtypes?)\b|'
                 r'chosen (?:creature|basic land) type|in addition to (?:its|their) other types|'
                 r'\b(?:lose|loses|losing) all (?:creature |land )?types\b|'
                 r'\b(?:is|are) (?:also )?(?:a |an )?(?:Plains|Islands?|Swamps?|Mountains?|Forests?|Goblins?|Dragons?|Soldiers?)\b',
                 text, re.I):
        return None
    if family == 'basic_count':
        return 'Land' in binding.get('types', []) and binding.get('basic') is True
    if family == 'check':
        return ('Land' in binding.get('types', [])
                and bool(set(parameters['land_subtypes']) & set(binding.get('subtypes', []))))
    if family == 'reveal':
        return bool(set(parameters['subtypes']) & set(binding.get('subtypes', [])))
    return None


def composition_assessment(fact, entering_row, main, unresolved_copies, bindings):
    condition = fact['entry_condition']
    family = condition['family']
    result = dict(outcome='unknown', actual_entry_state='not evaluated',
                  conditions_evaluated=False,
                  meaning='Deck composition support only; never actual condition satisfaction.')
    if family == 'always_tapped' or fact['entry']['status']=='no_entry_clause':
        result.update(outcome='not_applicable',
                      reason='No conditional entry family requires composition assessment.')
        return result
    if family in NON_COMPOSITION:
        result.update(outcome='not_composition_dependent',
                      reason='No deck-composition threshold is evaluated for this entry description.')
        return result
    if family not in ('basic_count', 'check', 'reveal'):
        result['reason'] = 'unrecognized entry condition'
        return result
    required = condition['parameters']['minimum']
    qualifying, uncertain, evidence = 0, unresolved_copies, []
    for row in main:
        quantity = row['quantity'] - (1 if row is entering_row else 0)
        if quantity <= 0:
            continue
        try:
            binding = bindings.bind(row['card'])
            match = _qualifies(row['card'], binding, family, condition['parameters'])
        except (ValueError, KeyError, TypeError):
            match = None
        if match is None:
            uncertain += quantity
        elif match:
            qualifying += quantity
            evidence.append(dict(title_id=row['card']['title_id'], arena_id=row['arena_id'],
                                 source_printing_id=binding.get('source_printing_id'),
                                 qualifying_copies=quantity))
    result.update(required_copies=required, qualifying_copies=qualifying,
                  uncertain_copies=uncertain, unresolved_main_copies=unresolved_copies,
                  entering_copies_excluded=1, qualifying_evidence=evidence)
    result['outcome'] = ('composition_support_present' if qualifying >= required else
                         'unknown' if uncertain else 'insufficient_qualifying_cards')
    return result
