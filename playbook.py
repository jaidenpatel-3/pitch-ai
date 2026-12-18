"""
playbook.py - toss, batting, team balance and rolling advice.
All wording lives in knowledge.py. This file only decides which lines apply to the conditions.
Lines tagged USER come from your own reasoning; the rest are paraphrased from the notes.
"""
from knowledge import (PLAYBOOK, INSPECTION_CUES, TEAM_BALANCE, REGION_EXTRA, ROLLER_LINES)

AUSTRALIA_GROUNDS = {'perth', 'brisbane', 'mcg', 'scg', 'adelaide', 'wamberal'}
REVERSE_REGIONS = {'pakistan', 'uae', 'bangladesh', 'india', 'sri lanka'}


def _share(result, feature, op, limit):
    s = result['sample'][feature]
    hit = (s >= limit) if op == '>=' else (s <= limit)
    return float(hit.mean())


def _signals(result, weather, time_of_day, fmt, styles=()):
    d = result['days']
    limited = (fmt == 'limited')
    first = 2 if limited else 1
    shown = [2, 3] if limited else [1, 2, 3, 4, 5]
    weather = [w.lower() for w in weather]
    sig = dict(limited=limited, first=first)
    sig['heat'] = (_share(result, 'evaporation', '>=', 7) >= 0.8) or 'hot' in weather or 'sunny' in weather
    sig['overcast'] = ('overcast' in weather or 'cloudy' in weather) and time_of_day in (None, 'morning')
    sig['green'] = d[first]['seam'][1] >= 5.5
    sig['dew'] = 'dew' in weather or time_of_day in ('evening', 'night')
    sig['light'] = time_of_day in ('evening', 'night')
    sig['late_wear'] = (not limited) and (d[5]['crumbling'][1] >= 4 or d[5]['cracking'][1] >= 4
                                          or (d[4]['spin'][1] + d[5]['spin'][1]) / 2 >= 5)
    sig['late_spin'] = (not limited) and (d[4]['spin'][1] + d[5]['spin'][1]) / 2 >= 5
    sig['red'] = _share(result, 'smectite', '<=', 30) >= 0.8
    sig['turning'] = sig['late_spin'] or sig['red'] or (limited and max(d[2]['spin'][1], d[3]['spin'][1]) >= 5)
    sig['quick'] = max(d[x]['pace'][1] for x in range(1, 6)) >= 7
    # an extremely flat pitch: little seam, spin, uneven bounce, or wide cracking, and no extreme pace,
    # or the user simply described it as flat
    model_flat = (all(d[x]['spin'][1] < 4 and d[x]['seam'][1] < 4 and d[x]['variability'][1] < 4 for x in shown)
                  and not sig['quick'] and d[5]['cracking'][1] < 5)
    sig['flat'] = model_flat or 'flat' in styles
    sig['dry'] = sig['heat'] or 'dry' in weather
    return sig


def toss_advice(result, weather, time_of_day=None, fmt=None, region=None, ground=None, styles=()):
    """Returns (points toward batting first, points toward bowling first, neutral notes, general note)."""
    sig = _signals(result, weather, time_of_day, fmt, styles)
    bat, bowl, neutral = [], [], []
    if not sig['limited']:                        # Tests
        if sig['heat']:
            bat.append(PLAYBOOK['toss_heat'])
        if sig['late_spin'] and not sig['flat']:
            bat.append(PLAYBOOK['toss_worn'])
        if sig['late_wear'] and not sig['flat']:
            if region == 'india':
                bat.append(PLAYBOOK['toss_india'])
                neutral.append(PLAYBOOK['toss_india_flat'])
            elif sig['dry']:
                bat.append(PLAYBOOK['toss_dry_worsening'])
        if sig['overcast']:
            bowl.append(PLAYBOOK['toss_overcast'])
        if sig['green'] or sig['overcast']:
            bowl.append(PLAYBOOK['toss_green'] if sig['green'] else None)
            bowl.append(PLAYBOOK['toss_bowl_lean'])
            bat.append(PLAYBOOK['toss_bat_confident'])
            if region == 'england':
                bat.append(PLAYBOOK['toss_england_bat'])
        bowl = [x for x in bowl if x]
    else:                                         # limited overs
        if sig['dew']:
            bowl.append(PLAYBOOK['toss_dew'])
            neutral.append(PLAYBOOK['toss_limited_pitch'])
        if sig['overcast']:
            bowl.append(PLAYBOOK['toss_overcast'])
    if sig['flat']:
        neutral.append(PLAYBOOK['toss_flat'])
    return bat, bowl, neutral, PLAYBOOK['toss_general']


def batting_advice(result, weather, time_of_day=None, fmt=None, region=None, ground=None, season=None, styles=()):
    sig = _signals(result, weather, time_of_day, fmt, styles)
    d, limited = result['days'], sig['limited']
    out = []
    if sig['green']:
        out.append(PLAYBOOK['bat_green'])
        out.append(PLAYBOOK['bat_leave'])
        if _share(result, 'compaction', '>=', 7) >= 0.8 and _share(result, 'start_moisture', '>=', 7) >= 0.8:
            out.append(PLAYBOOK['bat_damp_film'])
    if sig['quick']:
        out.append(PLAYBOOK['bat_quick'])
    if region == 'australia' or ground in AUSTRALIA_GROUNDS:
        out.append(PLAYBOOK['bat_australia'])
    if ground == 'mcg':
        out.append(PLAYBOOK['bat_tennis'])
    if (_share(result, 'smectite', '>=', 60) >= 0.8 and d[2]['pace'][1] >= 5.5 and d[2]['variability'][1] <= 3):
        out.append(PLAYBOOK['bat_true'])
    if d[2]['pace'][1] <= 3.8:
        out.append(PLAYBOOK['bat_slow'])
    if sig['red']:
        out.append(PLAYBOOK['bat_red'])
    if sig['turning']:
        out.append(PLAYBOOK['bat_footwork'])
        out.append(PLAYBOOK['bat_rough'])
    if not limited and d[2]['spin'][1] < 4:
        out.append(PLAYBOOK['bat_days23'])
    if sig['late_wear']:
        out.append(PLAYBOOK['bat_late'])
    if sig['late_wear']:
        out.append(PLAYBOOK['bat_cash_in'])
    elif limited and sig['dew']:
        out.append(PLAYBOOK['bat_cash_in_limited'])
    if _share(result, 'pre_cracks', '>=', 4) >= 0.8 or (not limited and d[5]['cracking'][1] >= 5):
        out.append(PLAYBOOK['bat_cracks'])
    if sig['light']:
        out.append(PLAYBOOK['bat_light'])
    if sig['dew']:
        out.append(PLAYBOOK['bat_dew'])
    if not limited and (region in REVERSE_REGIONS or (sig['dry'] and 'dry' in [w.lower() for w in weather])):
        out.append(PLAYBOOK['bat_reverse'])
    if ground in ('wanderers', 'dharamshala'):
        out.append(PLAYBOOK['bat_altitude'])
    if region == 'new zealand':
        out.append(PLAYBOOK['bat_nz'])
    if region == 'england' and season == 'spring':
        out.append(PLAYBOOK['bat_england_spring'])
    if region == 'england' and season == 'summer':
        out.append(PLAYBOOK['bat_england_summer'])
    return out


def team_balance(result, weather, time_of_day=None, fmt=None, region=None, styles=()):
    sig = _signals(result, weather, time_of_day, fmt, styles)
    pace_aid = sig['green'] or sig['quick'] or sig['overcast']
    spin_aid = sig['turning']
    out = []
    if pace_aid and spin_aid:
        out.append(TEAM_BALANCE['both'])
    if spin_aid:
        out.append(TEAM_BALANCE['spin'])
    if pace_aid:
        out.append(TEAM_BALANCE['pace'])
        if sig['green']:
            out.append(TEAM_BALANCE['seam'])
        if sig['overcast'] or region in ('england', 'new zealand') or 'humid' in [w.lower() for w in weather]:
            out.append(TEAM_BALANCE['swing'])
    if pace_aid and not sig['limited'] and (sig['dry'] or region in REVERSE_REGIONS):
        out.append(TEAM_BALANCE['reverse'])
    return out


def region_lines(region):
    """Ball and regional notes from the research."""
    return list(REGION_EXTRA.get(region, []))


def rolling_lines(result, rolling):
    """What the roller does, when the user said how the pitch was rolled."""
    out = []
    if not rolling:
        return out
    if rolling.get('roller') == 'heavy':
        heavy_cracks = _share(result, 'pre_cracks', '>=', 7) >= 0.8 or result['days'][5]['cracking'][1] >= 7
        if heavy_cracks:
            out.append(ROLLER_LINES['cracks'])
        elif rolling.get('when') in (None, 'between innings'):
            out.append(ROLLER_LINES['wear'])
    if rolling.get('speed') == 'slow':
        out.append(ROLLER_LINES['slow'])
    return out


def inspection_cues(result):
    """Checks a captain can make at the pitch, for the inputs the user has not given."""
    return [INSPECTION_CUES[k] for k in ('grass_cover', 'pre_cracks', 'compaction', 'start_moisture')
            if result['status'].get(k) == 'assumed']