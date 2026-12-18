"""
explain.py - chooses which research explanations and strategy lines apply.
All the wording lives in knowledge.py; this file only decides which lines to show.
"""
import numpy as np
from knowledge import RELATIONSHIPS, STRATEGY

ORDER = {'given': 0, 'implied': 1, 'assumed': 2}
PRETTY = {'ca_mg': 'calcium/magnesium ratio', 'esp': 'sodium level (ESP)', 'grass_cover': 'grass cover',
          'start_moisture': 'starting moisture', 'evaporation': 'climate dryness (1-10 scale)'}


def why_lines(result, limit=6, tags=False, sources=False, skip=(), as_pairs=False):
    """Mechanisms (the science) behind the prediction. Facts the user gave come first.
    A mechanism based on an assumed value is shown only if at least 80% of the 300
    plausible values would trigger it, and it is marked as assumed."""
    sample, status = result['sample'], result['status']
    found = []
    for r in RELATIONSHIPS:
        if r['id'] in skip:
            continue
        f, op, limit_value = r['when']
        hit = (sample[f] >= limit_value) if op == '>=' else (sample[f] <= limit_value)
        share = float(hit.mean())
        how = status[f]
        if how in ('given', 'implied') and share < 1:
            continue
        if how == 'assumed' and share < 0.8:
            continue
        note = ''
        if how == 'assumed':
            note = ' (based on an estimated %s of about %.1f)' % (PRETTY.get(f, f.replace('_', ' ')), result['effective'][f])
        elif how == 'implied':
            note = ' (inferred from your description)'
        text = r['text']
        if tags:
            text = '[%s] %s' % (r['outcome'], text)
        if sources:
            text += ' (%s)' % r['source']
        found.append((ORDER[how], text + note, r['source']))
    found.sort(key=lambda x: x[0])
    if as_pairs:
        return [(t, s) for _, t, s in found[:limit]]
    return [t for _, t, _s in found[:limit]]


def strategy_lines(result, weather, sources=False, fmt=None, time_of_day=None, season=None, skip=()):
    """Strategy lines from the research. Each line shows its source."""
    d = result['days']
    weather = [w.lower() for w in weather]
    lines = []

    limited = (fmt == 'limited')          # limited overs: days 4-5 breakup does not apply
    first = 2 if limited else 1           # limited overs resemble day 2-3 of a Test
    hot_share = float((result['sample']['evaporation'] >= 7).mean())
    if 'heat' not in skip and not limited and (hot_share >= 0.8 or 'hot' in weather or 'sunny' in weather):
        lines.append(STRATEGY['heat'])
    if 'overcast' not in skip and ('overcast' in weather or 'cloudy' in weather) and time_of_day in (None, 'morning'):
        lines.append(STRATEGY['overcast'])
    if 'green' not in skip and d[first]['seam'][1] >= 5.5:
        lines.append(STRATEGY['green'])
    if not limited and (d[4]['spin'][1] + d[5]['spin'][1]) / 2 >= 5.0:
        lines.append(STRATEGY['late_spin'])
    if not limited and d[5]['cracking'][1] >= 5.0 and d[5]['pace'][1] >= 6.0:
        lines.append(STRATEGY['wide_cracks'])
    if 'dew' not in skip and ('dew' in weather or time_of_day in ('evening', 'night')):
        lines.append(STRATEGY['dew'])
    if time_of_day == 'evening' and limited:
        lines.append(STRATEGY['evening_split'])
    if 'humid' in weather or 'rain' in weather or 'rainy' in weather or season == 'monsoon':
        lines.append(STRATEGY['humid'])
    return [('%s (%s)' % (text, src)) if sources else text for text, src in lines]