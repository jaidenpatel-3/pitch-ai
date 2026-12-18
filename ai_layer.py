"""
ai_layer.py - the Claude layer.

Claude has two jobs here, and neither one produces the numbers:
  1. READ   a free-text description (any phrasing, typos are fine) into the same fields the keyword
            reader fills in, plus a list of conditions it could not map to an input.
  2. WRITE  a short summary from facts the tool has already worked out (the model's scores and the
            research lines). A check rejects any summary that contains a number that was not in the facts.

The numbers always come from the model. If there is no API key, or a call fails, the tool falls back
to the keyword reader, so nothing breaks.

Setup: the key lives in the ANTHROPIC_API_KEY environment variable (a Codespaces secret). Never put it in code.
"""
import json
import os
import re

from knowledge import GROUND_PROFILES, REGION_NOTES, MONTHS, LEVEL_RANGES, ROLL_WHEN, WEATHER_EVAP_SHIFT
from parser import parse

# Cheap and fast. Change WRITE_MODEL to 'claude-sonnet-5-5' if you want stronger writing (it costs more).
READ_MODEL = 'claude-haiku-5-5'
WRITE_MODEL = 'claude-haiku-5-5'

CLIENT = None            # tests can put a stand-in client here

NUMBER_INPUTS = ['clay', 'silt', 'sand', 'smectite', 'esp', 'ca_mg', 'organic',
                 'grass_cover', 'compaction', 'start_moisture', 'pre_cracks']
LEVEL_INPUTS = list(LEVEL_RANGES.keys())
LEVELS = ['none', 'low', 'moderate', 'high', 'extreme']
WEATHER_WORDS = sorted(set(list(WEATHER_EVAP_SHIFT.keys()) + ['dew']))
COUNTRIES = sorted(REGION_NOTES.keys())

# how each input is written back out as a phrase the keyword reader already understands
NOUN = {'grass_cover': 'grass cover', 'compaction': 'compaction', 'start_moisture': 'moisture', 'clay': 'clay',
        'silt': 'silt', 'sand': 'sand', 'smectite': 'smectite', 'esp': 'sodium', 'organic': 'organic matter',
        'pre_cracks': 'cracks', 'ca_mg': 'calcium magnesium ratio'}
LEVEL_WORD = {'none': 'minimal', 'low': 'low', 'moderate': 'moderate', 'high': 'high', 'extreme': 'extreme'}

READ_SCHEMA = {
    'type': 'object',
    'properties': {
        'numbers': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'input': {'type': 'string', 'enum': NUMBER_INPUTS}, 'value': {'type': 'number'}},
            'required': ['input', 'value'], 'additionalProperties': False}},
        'levels': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'input': {'type': 'string', 'enum': LEVEL_INPUTS}, 'level': {'type': 'string', 'enum': LEVELS}},
            'required': ['input', 'level'], 'additionalProperties': False}},
        'pitch_words': {'type': 'array', 'items': {'type': 'string', 'enum': ['grassy', 'flat', 'hard', 'plain', 'soft']}},
        'ground': {'type': 'string', 'enum': list(GROUND_PROFILES.keys()) + ['none']},
        'country': {'type': 'string', 'enum': COUNTRIES + ['none']},
        'place': {'type': 'string'},
        'format': {'type': 'string', 'enum': ['test', 'limited', 'none']},
        'time_of_day': {'type': 'string', 'enum': ['morning', 'afternoon', 'evening', 'night', 'none']},
        'month': {'type': 'string', 'enum': MONTHS + ['none']},
        'season': {'type': 'string', 'enum': ['summer', 'winter', 'spring', 'autumn', 'monsoon', 'none']},
        'weather': {'type': 'array', 'items': {'type': 'string', 'enum': WEATHER_WORDS}},
        'amateur_level': {'type': 'boolean'},
        'roller': {'type': 'string', 'enum': ['none', 'light', 'heavy', 'over', 'rolled', 'not_stated']},
        'roller_speed': {'type': 'string', 'enum': ['slow', 'fast', 'not_stated']},
        'rolled_when': {'type': 'string'},
        'not_modeled': {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': ['numbers', 'levels', 'pitch_words', 'ground', 'country', 'place', 'format', 'time_of_day',
                 'month', 'season', 'weather', 'amateur_level', 'roller', 'roller_speed', 'rolled_when',
                 'not_modeled'],
    'additionalProperties': False,
}

READ_SYSTEM = """You read a description of a cricket pitch and fill in a form. Rules:
- Record only what the user states. Never guess, infer, or add outside knowledge. Use 'none', 'not_stated', an empty string, or an empty list for anything not stated.
- numbers: only when the user gives an explicit number for an input.
- levels: when the user describes an input in words, choose none (minimal or absent), low, moderate, high, or extreme (a lush 'garden').
- Inputs: clay, silt, sand (fine sand), smectite (the swelling-clay share), esp (sodium), ca_mg (calcium to magnesium ratio), organic (organic matter), grass_cover (how much grass), compaction (how hard and compacted the surface is), start_moisture (moisture at the start), pre_cracks (cracks already visible before play).
- pitch_words: grassy, flat, hard, plain, or soft, only if the user describes the pitch that way.
- ground: only if the user names one of the listed grounds. country: the country the user names, or that a named city or ground is in. place: the city or ground the user wrote if it is not one of the listed grounds, otherwise an empty string.
- format: 'limited' for any T20, ODI, limited-overs, or league match such as the IPL; 'test' for a Test or multi-day match.
- time_of_day is the time of the MATCH. Phrases like 'rolled last night' describe when the pitch was prepared, not the match time.
- roller, roller_speed, rolled_when: only if the user says how the pitch was rolled; rolled_when is a short phrase such as 'this morning'.
- not_modeled: every condition the user mentions that is not one of the inputs above, such as boundary size, wind, a slope, the opposition, or the type of ball, each in a few words in the user's own words."""

WRITE_SYSTEM = """You write a short summary of a cricket pitch for a coach, using ONLY the facts provided.
Rules: do not add any number, claim, or advice that is not in the facts. Do not name sources. Where the facts point both ways, say so plainly. Mention once that the scores are relative estimates, not measurements. Use American spelling and Oxford commas, plain language, and 120 to 180 words in one or two short paragraphs, with no headings and no lists."""


def available():
    """True if an API key is set and the anthropic package is installed."""
    if CLIENT is not None:
        return True
    if not os.environ.get('ANTHROPIC_API_KEY'):
        return False
    try:
        import anthropic  # noqa: F401
        return True
    except ImportError:
        return False


def _client():
    if CLIENT is not None:
        return CLIENT
    import anthropic
    return anthropic.Anthropic()


def _call(model, system, user, schema=None, max_tokens=2000):
    kwargs = dict(model=model, max_tokens=max_tokens, system=system,
                  messages=[{'role': 'user', 'content': user}])
    if schema:        # JSON outputs: the reply must match the schema
        kwargs['extra_body'] = {'output_config': {'format': {'type': 'json_schema', 'schema': schema}}}
    resp = _client().messages.create(**kwargs)
    return ''.join(b.text for b in resp.content if getattr(b, 'type', '') == 'text').strip()


def _to_text(data):
    """Write the form back out as plain phrases, so the keyword reader (one set of rules) does the rest."""
    parts = []
    for n in data.get('numbers', []):
        parts.append('%s %g' % (NOUN.get(n['input'], n['input']), n['value']))
    for lv in data.get('levels', []):
        parts.append('%s %s' % (LEVEL_WORD[lv['level']], NOUN.get(lv['input'], lv['input'])))
    parts += data.get('pitch_words', [])
    if data.get('ground', 'none') != 'none':
        parts.append(GROUND_PROFILES[data['ground']]['names'][0])
    if data.get('country', 'none') != 'none':
        parts.append('in ' + data['country'])
    if data.get('place'):
        parts.append(data['place'])
    if data.get('format') == 'limited':
        parts.append('T20')
    elif data.get('format') == 'test':
        parts.append('Test match')
    if data.get('time_of_day', 'none') != 'none':
        parts.append(data['time_of_day'])
    if data.get('month', 'none') != 'none':
        parts.append('in ' + data['month'])
    if data.get('season', 'none') != 'none':
        parts.append(data['season'])
    parts += data.get('weather', [])
    if data.get('amateur_level'):
        parts.append('club cricket')
    roller = data.get('roller', 'not_stated')
    if roller != 'not_stated':
        parts.append({'none': 'not rolled', 'light': 'light roller', 'heavy': 'heavy roller',
                      'over': 'over-rolled', 'rolled': 'rolled'}[roller])
        if data.get('roller_speed') == 'slow':
            parts.append('rolled slowly')
        elif data.get('roller_speed') == 'fast':
            parts.append('rolled quickly')
    return '. '.join(parts)


def read_description(text):
    """Claude reads the text; the keyword reader's rules turn it into inputs. Returns a parse()-style dict."""
    raw = _call(READ_MODEL, READ_SYSTEM, text, schema=READ_SCHEMA)
    data = json.loads(raw)
    info = parse(_to_text(data))
    when = (data.get('rolled_when') or '').strip().lower()
    if when and info.get('rolling'):                 # added after reading, so it is not mistaken for the match time
        info['rolling']['when'] = when
        info['notes'].append('The timing of the rolling (%s) was noted but is not modeled.' % when)
    info['not_modeled'] = [x.strip() for x in data.get('not_modeled', []) if x.strip()]
    info['ai_used'] = True
    return info


def _numbers(s):
    return set(re.findall(r'\d+(?:\.\d+)?', s))


def write_summary(facts):
    """Claude writes the summary from the facts. Returns None if it used a number that was not in the facts."""
    allowed = _numbers(facts)
    request = 'Facts:\n' + facts
    for attempt in range(2):
        text = _call(WRITE_MODEL, WRITE_SYSTEM, request, max_tokens=1500)
        extra = _numbers(text) - allowed
        if not extra:
            return text
        request = ('Facts:\n' + facts + '\n\nYour last attempt used figures that are not in the facts (' +
                   ', '.join(sorted(extra)) + '). Write it again using only figures that appear in the facts.')
    return None