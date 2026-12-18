"""
engine.py - the whole pipeline as one function, used by the web page (app.py).
chat.py does the same steps in the terminal.

analyze() takes what the user typed, reads it (with Claude if it is connected, otherwise with the
keyword reader), runs the model, and returns everything the page needs to show.
"""
import ai_layer
from parser import parse
from predict import predict_range
from explain import why_lines, strategy_lines
from playbook import (toss_advice, batting_advice, team_balance, region_lines, rolling_lines,
                      inspection_cues)
from knowledge import (STYLE_DEFAULTS, STYLE_CHECKS, REGION_NOTES, GROUND_PROFILES, FORMAT_NOTES,
                       LEVEL_NOTE, BASIS_TEXT, season_for, REGION_SEASON_NOTES)

NAMES = {
    'pace': 'Pace and bounce', 'seam': 'Seam movement', 'spin': 'Spin',
    'variability': 'Uneven bounce', 'cracking': 'Wide cracks', 'crumbling': 'Crumbling',
}
MEANING = {
    'pace': 'how fast the ball comes off the surface and how high it bounces',
    'seam': 'sideways movement off the surface (from grass and moisture)',
    'spin': 'how much the ball grips and turns',
    'variability': 'how unpredictable the bounce is (cracks and a loose surface)',
    'cracking': 'how far the surface has opened up',
    'crumbling': 'how much the surface is breaking into dust and loose pieces',
}
NICE = {'ca_mg': 'calcium/magnesium ratio', 'esp': 'sodium (ESP)', 'start_moisture': 'starting moisture',
        'grass_cover': 'grass cover', 'organic': 'organic matter', 'pre_cracks': 'visible cracks'}
BUCKET_WORD = {'none': 'minimal'}


def label(k):
    return NICE.get(k, k.replace('_', ' '))


def rname(r):
    return {'usa': 'USA', 'uae': 'UAE'}.get(r, r.title())


def band(v):
    """Words for a 0-10 score: minimal 0, low 1-3, moderate 4-6, high 7-8, extreme 9-10."""
    n = int(round(v))
    if n <= 0:
        return 'minimal'
    if n <= 3:
        return 'low'
    if n <= 6:
        return 'moderate'
    if n <= 8:
        return 'high'
    return 'extreme'


def fmt_range(lo, hi):
    return ('%g' % lo) if lo == hi else ('%g-%g' % (lo, hi))


def analyze(description, location='', fmt_text='', time_text='', season_text='', weather_text='',
            extra_text='', use_ai=True):
    ai_state = {'on': bool(use_ai and ai_layer.available())}
    status = []

    def understand(text):
        if ai_state['on']:
            try:
                return ai_layer.read_description(text)
            except Exception as e:
                status.append('Claude could not be reached (%s: %s), so the keyword reader was used.'
                              % (type(e).__name__, str(e)[:160]))
                ai_state['on'] = False
        return parse(text)

    info = understand(description) if description.strip() else parse('')
    info.setdefault('not_modeled', [])

    def merge(new):
        for k, v in new['known'].items():
            info['known'][k] = v
            info['ranges'].pop(k, None)
            info['buckets'].pop(k, None)
        for k, v in new['ranges'].items():
            if k not in info['known']:
                info['ranges'][k] = v
                info['buckets'][k] = new['buckets'].get(k, '')
        for key in ('types', 'regions', 'grounds', 'formats', 'weather', 'level', 'ignored', 'places', 'notes'):
            for item in new[key]:
                if item not in info[key]:
                    info[key].append(item)
        for key in ('time', 'month', 'season_word', 'rolling'):
            if new[key]:
                info[key] = new[key]
        for item in new.get('not_modeled', []):
            if item not in info['not_modeled']:
                info['not_modeled'].append(item)

    # anything else, then the optional fields (keyword reader first, Claude only if it found nothing)
    if extra_text.strip():
        merge(understand(extra_text))
    checks = {
        'location': (location, lambda: bool(info['grounds'] or info['regions'])),
        'format': (fmt_text, lambda: bool(info['formats'])),
        'time': (time_text, lambda: bool(info['time'])),
        'season': (season_text, lambda: bool(info['month'] or info['season_word'])),
        'weather': (weather_text, lambda: bool(info['weather'])),
    }
    unrecognized = []
    for what, (answer, have) in checks.items():
        if not answer.strip() or have():
            continue
        merge(parse(answer))
        if not have() and ai_state['on']:
            merge(understand(answer))
        if not have():
            unrecognized.append(what)

    # pitch words imply grass cover or compaction
    implied, conflicts = {}, []
    for style in info['types']:
        for key, value in STYLE_DEFAULTS[style].items():
            if key in implied and implied[key] != value:
                conflicts.append(key)
                implied[key] = (implied[key] + value) / 2
            else:
                implied[key] = value

    known, ranges = dict(info['known']), dict(info['ranges'])
    ground_id = info['grounds'][0] if info['grounds'] else None
    profile = GROUND_PROFILES.get(ground_id)
    region = info['regions'][0] if info['regions'] else (profile['region'] if profile else None)
    fmt = info['formats'][0] if info['formats'] else None
    time_of_day = info['time']
    season = info['season_word'] or (season_for(info['month'], region) if info['month'] else None)

    warnings = []
    for style, key, direction, limit, message in STYLE_CHECKS:
        if style not in info['types']:
            continue
        value = known.get(key, sum(ranges[key]) / 2 if key in ranges else None)
        if value is None:
            continue
        if (direction == 'below' and value < limit) or (direction == 'above' and value > limit):
            warnings.append(message)
    if conflicts:
        warnings.append('Your words disagree about %s, so the middle value was used.' % ', '.join(conflicts))
    for what in unrecognized:
        if what == 'location':
            warnings.append('The place you gave is not one the research covers yet, so no regional ranges were used.')
        else:
            warnings.append('The %s you gave was not recognized, so it was left out.' % what.replace('time', 'time of day'))
    if info['ignored']:
        from predict import RANGES
        warnings.append('Ignored (outside the allowed range): ' + ', '.join(
            '%s %g (allowed %g-%g)' % (label(k), v, RANGES[k][0], RANGES[k][1]) for k, v in info['ignored']))

    # ---- what was understood ----
    understood = []
    if profile:
        understood.append(('Ground', profile['title']))
    elif info['places']:
        understood.append(('Location', info['places'][0].title() + ((' (' + rname(region) + ')') if region else '')))
    elif region:
        understood.append(('Region', rname(region)))
    if fmt:
        understood.append(('Format', 'limited overs' if fmt == 'limited' else 'Test'))
    if time_of_day:
        understood.append(('Time of day', time_of_day))
    if info['month'] or season:
        understood.append(('Time of year', ', '.join(x for x in [info['month'].title() if info['month'] else None, season] if x)))
    if info['weather']:
        understood.append(('Weather', ', '.join(info['weather'])))
    if info['types']:
        understood.append(('Pitch words', ', '.join(info['types'])))
    for k, v in known.items():
        understood.append((label(k).capitalize(), '%g' % v))
    for k, (lo, hi) in ranges.items():
        word = BUCKET_WORD.get(info['buckets'].get(k), info['buckets'].get(k, ''))
        understood.append((label(k).capitalize(), '%s (read as %s)' % (word, fmt_range(lo, hi))))

    result = predict_range(known, implied, region, info['weather'], ground=ground_id,
                           known_ranges=ranges, season=season)
    warnings += result['warnings']
    days_shown = [2, 3] if fmt == 'limited' else [1, 2, 3, 4, 5]

    table = []
    for key, name in NAMES.items():
        cells = []
        for d in days_shown:
            low, mid, high = result['days'][d][key]
            a, b = band(low), band(high)
            cells.append(dict(day=d, low=low, mid=mid, high=high, band=band(mid),
                              word=a if a == b else '%s-%s' % (a, b)))
        table.append(dict(key=key, name=name, meaning=MEANING[key], cells=cells))
    types = [result['types'][d] for d in days_shown]

    # ---- the advice sections (each item is (text, source)) ----
    skip_why = ('heat',) if fmt == 'limited' else ()
    why = why_lines(result, skip=skip_why, as_pairs=True)           # (text, source) pairs
    expect = [(t, '') for t in strategy_lines(result, info['weather'], fmt=fmt, time_of_day=time_of_day,
                                              season=season, skip=('heat', 'overcast', 'green', 'dew'))]
    expect += region_lines(region) + rolling_lines(result, info.get('rolling'))
    bat_first, bowl_first, neutral, general = toss_advice(result, info['weather'], time_of_day, fmt, region,
                                                          ground_id, styles=info['types'])
    plan = batting_advice(result, info['weather'], time_of_day, fmt, region, ground_id, season, styles=info['types'])
    balance = team_balance(result, info['weather'], time_of_day, fmt, region, styles=info['types'])
    cues = inspection_cues(result)

    about = None
    if profile:
        about = dict(title=profile['title'], note=profile['note'], basis=BASIS_TEXT[profile['basis']])
    elif region in REGION_NOTES:
        about = dict(title=rname(region), note=REGION_NOTES[region], basis=None)
    season_note = REGION_SEASON_NOTES.get((region, season))

    summary, summary_status = None, None
    if ai_state['on']:
        try:
            facts = _facts(understood, table, types, days_shown, why, expect, bat_first, bowl_first, neutral,
                           plan, balance, about, info)
            summary = ai_layer.write_summary(facts)
            if not summary:
                summary_status = 'The written summary was left out because it could not be checked against the model output.'
        except Exception as e:
            summary_status = 'Claude could not be reached for the written summary (%s).' % type(e).__name__

    assumed = [label(k) for k, v in result['status'].items() if v == 'assumed' and k != 'evaporation']
    given = [label(k) for k, v in result['status'].items() if v == 'given']
    return dict(understood=understood, warnings=warnings, notes=info['notes'], not_modeled=info['not_modeled'],
                status=status, ai_used=ai_state['on'], summary=summary, summary_status=summary_status,
                days_shown=days_shown, table=table, types=types, why=why, expect=expect,
                toss=dict(bat=bat_first, bowl=bowl_first, neutral=neutral, general=general),
                plan=plan, balance=balance, cues=cues, about=about, season_note=season_note,
                level_note=LEVEL_NOTE if info['level'] else None,
                format_note=FORMAT_NOTES['limited'] if fmt == 'limited' else None,
                assumed=assumed, given=given, fmt=fmt)


def _facts(understood, table, types, days_shown, why, expect, bat_first, bowl_first, neutral, plan, balance,
           about, info):
    """Everything the tool worked out, as plain facts for Claude to summarize."""
    f = ['%s: %s' % (a, b) for a, b in understood]
    f.append('Scores run from 0 to 10 and are relative estimates, not measurements.')
    for i, d in enumerate(days_shown):
        row = ', '.join('%s %s (%.1f)' % (r['name'].lower(), r['cells'][i]['band'], r['cells'][i]['mid'])
                        for r in table)
        f.append('Day %d: %s; likely pitch type %s' % (d, row, types[i]))
    f += ['Key factor: ' + t for t, _ in why]
    f += ['What to expect: ' + t for t, _ in expect]
    f += ['Toss, points toward batting first: ' + t for t, _ in bat_first]
    f += ['Toss, points toward bowling first: ' + t for t, _ in bowl_first]
    f += ['Toss, depends on conditions: ' + t for t, _ in neutral]
    f += ['Batting: ' + t for t, _ in plan]
    f += ['Team balance: ' + t for t, _ in balance]
    if about:
        f.append('About %s: %s' % (about['title'], about['note']))
    f += ['Mentioned but not used in the scores: ' + x for x in info['not_modeled']]
    return '\n'.join(f)