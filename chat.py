import re
import textwrap
from string import capwords
import ai_layer
from predict import predict_range, RANGES
from parser import parse
from explain import why_lines, strategy_lines
from playbook import (toss_advice, batting_advice, inspection_cues, team_balance, region_lines,
                      rolling_lines)
from knowledge import (STYLE_DEFAULTS, STYLE_CHECKS, REGION_NOTES, REGION_PRIORS, GROUND_PROFILES,
                       FORMAT_NOTES, LEVEL_NOTE, BASIS_TEXT, season_for, REGION_SEASON_NOTES)

# switches
SHOW_SOURCES = False         # show source codes after each line (useful for your write-up)
SHOW_SCIENCE_TAGS = False    # show the Atoms / Cells / Life tag on each explanation
SHOW_RANGES = False          # show the full low-high numbers in the table, not just words
SHOW_CHECKS = True           # suggest what to look at on the pitch for details you did not give
USE_AI = True                # use Claude to read your descriptions and write the summary (needs an API key)

SOURCE_CODE = r'(?:B\d|CD|USER|ICC template|T\d+\.\d+|T\d\.\d|Fig [\d.]+)'
NICE = {'ca_mg': 'calcium/magnesium ratio', 'esp': 'sodium (ESP)', 'start_moisture': 'starting moisture',
        'grass_cover': 'grass cover', 'organic': 'organic matter', 'pre_cracks': 'visible cracks'}
BUCKET_WORD = {'none': 'minimal'}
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
BANDS = ['minimal', 'low', 'moderate', 'high', 'extreme']


def clean(text):
    if SHOW_SOURCES:
        return text
    return re.sub(r'\s*\(' + SOURCE_CODE + r'(?:,\s*' + SOURCE_CODE + r')*\)', '', text)


def band(v):
    """Words for a 0-10 score, on your scale: low 1-3, moderate 4-6, high 7-8, extreme 9-10."""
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


def cell(t):
    low, mid, high = t
    a, b = band(low), band(high)
    word = a if a == b else '%s-%s' % (a, b)
    if SHOW_RANGES:
        return ('%s (%.1f; %.1f-%.1f)' % (word, mid, low, high)).ljust(30)
    return ('%s (%.1f)' % (word, mid)).ljust(22)


def label(k):
    return NICE.get(k, k.replace('_', ' '))


def rname(r):
    return {'usa': 'USA', 'uae': 'UAE'}.get(r, r.title())


def fmt_range(lo, hi):
    return ('%g' % lo) if lo == hi else ('%g-%g' % (lo, hi))


print('Pitch Condition Predictor')
print('Describe the pitch in your own words, with numbers, descriptions, or both.')
print('  For example:  grass cover 8, clay 55      or      high grass cover, black soil, Eden Gardens')
print('Descriptive words are read on a scale: low (1-3), moderate (4-6), high (7-8),')
print('extreme (9-10, a "garden"). Whatever you leave out is estimated across plausible values.')
ai_on = USE_AI and ai_layer.available()


def understand(text):
    """Read text with Claude when it is connected, otherwise with the keyword reader."""
    global ai_on
    if ai_on:
        try:
            return ai_layer.read_description(text)
        except Exception as e:
            print('  (Claude could not be reached, so the keyword reader is being used instead. Reason: %s: %s)'
                  % (type(e).__name__, str(e)[:200]))
            ai_on = False
    return parse(text)


if ai_on:
    print('Claude is connected: write in plain sentences, and typos are fine.')
else:
    print('Claude is not connected, so a simpler keyword reader is being used.')
text = input('\nYour description: ')
info = understand(text)
info.setdefault('not_modeled', [])


def merge(new):
    """Add everything found in a new piece of text to the description."""
    for k, v in new['known'].items():              # a typed number beats a described level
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


def noted(new):
    """Short list of what was picked up from a piece of text."""
    out = []
    for k, v in new['known'].items():
        out.append('%s %g' % (label(k), v))
    for k, (lo, hi) in new['ranges'].items():
        out.append('%s %s (%s)' % (BUCKET_WORD.get(new['buckets'].get(k), new['buckets'].get(k, '')),
                                   label(k), fmt_range(lo, hi)))
    out += ['%s pitch' % t for t in new['types']]
    out += [GROUND_PROFILES[g]['title'] for g in new['grounds']]
    out += [capwords(p) for p in new['places']] + [rname(r) for r in new['regions'] if r not in new['places']]
    out += ['%s format' % ('limited-overs' if f == 'limited' else 'Test') for f in new['formats']]
    out += new['weather']
    for key in ('time', 'month', 'season_word'):
        if new[key]:
            out.append(new[key])
    return out


# ---- anything else the user wants to add --------------------------------------------------
print('\nAnything else about the pitch or the conditions? Add soil, grass, moisture, cracks, how the pitch')
print('was rolled (the roller and when), the weather, or anything else you know, as many times as you like.')
print('Press Enter when you are done.')
for _ in range(10):
    extra = input('Add more: ').strip()
    if extra == '':
        break
    new = understand(extra)
    found = noted(new)
    merge(new)
    if found:
        print('  Noted:', ', '.join(found))
    for n in new['notes']:
        print('  Note:', n)
    if not found and not new['notes']:
        print('  I did not pick up any pitch details from that. Try for example: low compaction, high moisture, visible cracks, heavy roller this morning, clay 55.')

# ---- the context questions: only for what is still missing --------------------------------
KNOWN_PLACES = sorted(set([rname(r) for r in REGION_NOTES] + [g['title'] for g in GROUND_PROFILES.values()]))


def have(what):
    if what == 'location':
        return bool(info['grounds'] or info['regions'])
    if what == 'format':
        return bool(info['formats'])
    if what == 'time':
        return bool(info['time'])
    if what == 'season':
        return bool(info['month'] or info['season_word'])
    if what == 'weather':
        return bool(info['weather'])


QUESTIONS = [
    ('location', 'Where is the match? A ground, city, or country: '),
    ('format', 'Format? Test, ODI, T20, or a league such as the IPL: '),
    ('time', 'Time of day? Morning, afternoon, evening, or night: '),
    ('season', 'Month or season? For example March, summer, or monsoon: '),
    ('weather', 'Weather? For example hot, sunny, overcast, humid, or damp: '),
]


def absorb(what, answer):
    """Read an answer to one of the questions. Returns True if it was understood."""
    merge(parse(answer))
    if not have(what) and ai_on:
        merge(understand(answer))
    return have(what)


skipped = []
if any(not have(w) for w, _ in QUESTIONS):
    print('\nJust a few more details:')
for what, prompt in QUESTIONS:
    if have(what):
        continue
    answer = input(prompt).strip()
    if answer == '':
        skipped.append((what, prompt))
    elif not absorb(what, answer):
        if what == 'location':
            print('  I do not have research on that place yet. I know about:', ', '.join(KNOWN_PLACES) + '.')
            print('  If you tell me the country, I can use that instead.')
        else:
            print('  I did not recognize that, so I will continue without it.')

if skipped:
    print('\nJust a few more details, if you have them:')
    for what, prompt in skipped:
        answer = input(prompt).strip()
        if answer:
            absorb(what, answer)

# ---- put it all together -------------------------------------------------------------------
implied, conflicts = {}, []
for style in info['types']:
    for key, value in STYLE_DEFAULTS[style].items():
        if key in implied and implied[key] != value:
            conflicts.append(key)
            implied[key] = (implied[key] + value) / 2
        else:
            implied[key] = value

known = dict(info['known'])
ranges = dict(info['ranges'])
ground_id = info['grounds'][0] if info['grounds'] else None
profile = GROUND_PROFILES.get(ground_id)
region = info['regions'][0] if info['regions'] else (profile['region'] if profile else None)
fmt = info['formats'][0] if info['formats'] else None
time_of_day = info['time']
season = info['season_word'] or (season_for(info['month'], region) if info['month'] else None)

print('\nI understood:')
if profile:
    print('  Ground:', profile['title'])
elif info['places']:
    print('  Location: %s%s' % (capwords(info['places'][0]), (' (' + rname(region) + ')') if region else ''))
elif region:
    print('  Region:', rname(region))
if fmt:
    print('  Format:', 'limited overs' if fmt == 'limited' else 'Test')
if time_of_day:
    print('  Time of day:', time_of_day)
if info['month'] or season:
    print('  Time of year:', ', '.join(x for x in [info['month'].title() if info['month'] else None, season] if x))
if info['weather']:
    print('  Weather:', ', '.join(info['weather']))
if info['types']:
    print('  Pitch type words:', ', '.join(info['types']))
for k, v in known.items():
    print('  %s: %g' % (label(k).capitalize(), v))
for k, (lo, hi) in ranges.items():
    word = BUCKET_WORD.get(info['buckets'].get(k), info['buckets'].get(k, ''))
    print('  %s: %s, read as %s' % (label(k).capitalize(), word, fmt_range(lo, hi)))
for n in info['notes']:
    print('  Note:', n)
if info['ignored']:
    print('  Ignored (outside the allowed range): ' + ', '.join(
        '%s %g (allowed %g-%g)' % (label(k), v, RANGES[k][0], RANGES[k][1]) for k, v in info['ignored']))
if info['not_modeled']:
    print('  Noted but not modeled: ' + '; '.join(info['not_modeled']) + '.')
if conflicts:
    print('  Note: your words disagree about', ', '.join(conflicts), '- I used the middle value.')
for style, key, direction, limit, message in STYLE_CHECKS:
    if style not in info['types']:
        continue
    if key in known:                                   # a typed number, or the middle of a described range
        value = known[key]
    elif key in ranges:
        value = sum(ranges[key]) / 2
    else:
        continue
    if (direction == 'below' and value < limit) or (direction == 'above' and value > limit):
        print('  WARNING:', message)

result = predict_range(known, implied, region, info['weather'], ground=ground_id,
                       known_ranges=ranges, season=season)

print('\n' + '=' * 78)
assumed = [k for k, v in result['status'].items() if v == 'assumed' and k != 'evaporation']
given = [k for k, v in result['status'].items() if v == 'given']
print('Inputs provided:', ', '.join(label(k) for k in given) if given else 'none')
inferred = [k for k in implied if k not in given]
if inferred:
    print('Inferred from your description:', ', '.join(label(k) for k in inferred))
if result['ground_used']:
    print('Typical soil ranges for', profile['title'], 'applied.')
elif result['region_used']:
    print('Typical soil ranges for', rname(region), 'applied.')
print('Estimated across plausible values:', ', '.join(label(k) for k in assumed) if assumed else 'none')
for w in result['warnings']:
    print('WARNING:', w)

days_shown = [2, 3] if fmt == 'limited' else [1, 2, 3, 4, 5]
if fmt == 'limited':
    print('\n' + clean(FORMAT_NOTES['limited']))
width = 30 if SHOW_RANGES else 22
print('\nPredicted conditions by day of the match:\n')
print(''.ljust(17) + ''.join(('Day %d' % d).ljust(width) for d in days_shown))
for key, name in NAMES.items():
    print(name.ljust(17) + ''.join(cell(result['days'][d][key]).ljust(width) for d in days_shown))
print('Likely type'.ljust(17) + ''.join(result['types'][d].ljust(width) for d in days_shown))

print('\nHow to read this: each row is a 0-10 scale (0 = none, 10 = extreme). The words follow')
print('the same scale: minimal (0), low (1-3), moderate (4-6), high (7-8), extreme (9-10). The number')
print('in brackets is the best single estimate. A pair such as "moderate-high" means it could fall')
print('in either band, because some details were not given.')
for key, name in NAMES.items():
    print('  %s  %s' % (name.ljust(15), MEANING[key]))

def build_facts():
    """Everything the tool has worked out, as plain facts for Claude to summarize."""
    f = []
    if profile:
        f.append('Ground: ' + profile['title'])
    elif region:
        f.append('Region: ' + rname(region))
    if fmt:
        f.append('Format: ' + ('limited overs' if fmt == 'limited' else 'Test'))
    if time_of_day:
        f.append('Time of day: ' + time_of_day)
    if season:
        f.append('Time of year: ' + season)
    if info['weather']:
        f.append('Weather: ' + ', '.join(info['weather']))
    for k, v in known.items():
        f.append('Given: %s %g' % (label(k), v))
    for k, (lo, hi) in ranges.items():
        f.append('Described: %s %s' % (BUCKET_WORD.get(info['buckets'].get(k), info['buckets'].get(k, '')), label(k)))
    f.append('Scores run from 0 to 10 and are relative estimates, not measurements.')
    for d in days_shown:
        row = ', '.join('%s %s (%.1f)' % (NAMES[k].lower(), band(result['days'][d][k][1]), result['days'][d][k][1])
                        for k in NAMES)
        f.append('Day %d: %s; likely pitch type %s' % (d, row, result['types'][d]))
    for line in why_lines(result, skip=('heat',) if fmt == 'limited' else ()):
        f.append('Key factor: ' + line)
    for line in strategy_lines(result, info['weather'], fmt=fmt, time_of_day=time_of_day, season=season,
                               skip=('heat', 'overcast', 'green', 'dew')):
        f.append('What to expect: ' + line)
    for item in region_lines(region) + rolling_lines(result, info['rolling']):
        f.append('What to expect: ' + item[0])
    b, w, n, g = toss_advice(result, info['weather'], time_of_day, fmt, region, ground_id, styles=info['types'])
    for item in b:
        f.append('Toss, points toward batting first: ' + item[0])
    for item in w:
        f.append('Toss, points toward bowling first: ' + item[0])
    for item in n:
        f.append('Toss, depends on conditions: ' + item[0])
    for item in batting_advice(result, info['weather'], time_of_day, fmt, region, ground_id, season, styles=info['types']):
        f.append('Batting: ' + item[0])
    for item in team_balance(result, info['weather'], time_of_day, fmt, region, styles=info['types']):
        f.append('Team balance: ' + item[0])
    if profile:
        f.append('About the ground: ' + clean(profile['note']))
    elif region in REGION_NOTES:
        f.append('About the region: ' + clean(REGION_NOTES[region]))
    for item in info['not_modeled']:
        f.append('Mentioned but not used in the scores: ' + item)
    return '\n'.join(f)


if ai_on:
    try:
        summary = ai_layer.write_summary(build_facts())
        if summary:
            print('\nIn short:')
            for para in summary.split('\n\n'):
                print(textwrap.fill(para.strip(), 100, initial_indent='  ', subsequent_indent='  '))
        else:
            print('\n(The written summary was left out because it could not be checked against the model output.)')
    except Exception as e:
        print('\n(Claude could not be reached for the written summary. Reason: %s: %s)' % (type(e).__name__, str(e)[:200]))

lines = why_lines(result, tags=SHOW_SCIENCE_TAGS, sources=SHOW_SOURCES,
                  skip=('heat',) if fmt == 'limited' else ())
if lines:
    print('\nKey factors:')
    for line in lines:
        print(' -', line)

def with_source(item):
    text, source = item
    return ('%s (%s)' % (text, source)) if SHOW_SOURCES else text


tips = strategy_lines(result, info['weather'], sources=SHOW_SOURCES, fmt=fmt,
                      time_of_day=time_of_day, season=season, skip=('heat', 'overcast', 'green', 'dew'))
expect = tips + [with_source(x) for x in region_lines(region)] + \
    [with_source(x) for x in rolling_lines(result, info['rolling'])]
if expect:
    print('\nWhat to expect:')
    for line in expect:
        print(' -', line)

bat_first, bowl_first, neutral, general = toss_advice(result, info['weather'], time_of_day, fmt, region, ground_id, styles=info['types'])
print('\nToss:')
if bat_first:
    print('  Points toward batting first:')
    for item in bat_first:
        print('   -', with_source(item))
if bowl_first:
    print('  Points toward bowling first:')
    for item in bowl_first:
        print('   -', with_source(item))
if bat_first and bowl_first:
    print('  The research gives arguments both ways here and does not rank them.')
elif not bat_first and not bowl_first and not neutral:
    print('  The research gives no strong toss signal for these conditions.')
if neutral:
    print('  Depends on the conditions:')
    for item in neutral:
        print('   -', with_source(item))
print(' ', with_source(general))

plan = batting_advice(result, info['weather'], time_of_day, fmt, region, ground_id, season, styles=info['types'])
if plan:
    print('\nBatting plan:')
    for item in plan:
        print(' -', with_source(item))

balance = team_balance(result, info['weather'], time_of_day, fmt, region, styles=info['types'])
if balance:
    print('\nTeam balance:')
    for item in balance:
        print(' -', with_source(item))

cues = inspection_cues(result) if SHOW_CHECKS else []
if cues:
    print('\nTo sharpen this estimate, check the pitch itself:')
    for item in cues:
        print(' -', with_source(item))
    print('Then add what you find, for example: wide cracks, low compaction, high moisture.')

if profile:
    print('\nAbout', profile['title'] + ':')
    print(' ', clean(profile['note']))
    print('  Soil data:', BASIS_TEXT[profile['basis']] + '.')
elif region in REGION_NOTES:
    print('\nAbout', rname(region) + ':')
    print(' ', clean(REGION_NOTES[region]))
if (region, season) in REGION_SEASON_NOTES:
    print(' ', clean(REGION_SEASON_NOTES[(region, season)]))
for g in info['grounds'][1:]:
    print('\n(You also mentioned', GROUND_PROFILES[g]['title'] + '; only the first ground is used.)')
for r in info['regions'][1:]:
    print('\n(You also mentioned', r + '; only the first region is used.)')

if info['level']:
    print('\n' + LEVEL_NOTE)

print('\nRanges reflect the inputs not provided only. Scores are relative model estimates,')
print('not measurements of an actual pitch.')