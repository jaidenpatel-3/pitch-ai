import re
from predict import RANGES
from knowledge import (REGION_NOTES, ALIASES, WEATHER_EVAP_SHIFT, GROUND_PROFILES, FORMATS, LEVEL_WORDS,
                       LEVELS, LEVEL_RANGES, NOUNS, PHRASES, TIME_WORDS,
                       CITY_REGION, MONTHS, SEASON_WORDS, ROLL_WORDS, ROLL_BASE, ROLL_SPEED,
                       ROLL_WHEN, LEVEL_ORDER)

# ---------- EDIT THIS SECTION as your research grows ----------
PITCH_WORDS = {
    'grassy': ['grassy', 'green', 'seam', 'seaming'],
    'flat':   ['flat', 'level', 'road'],
    'hard':   ['hard', 'compacted', 'firm', 'baked'],
    'plain':  ['plain', 'neutral', 'normal'],
    'soft':   ['soft', 'spongy', 'slow'],
}
SOIL_WORDS = {
    'clay':           ['clay'],
    'silt':           ['silt'],
    'sand':           ['sand'],
    'smectite':       ['smectite', 'montmorillonite'],
    'esp':            ['esp', 'sodium'],
    'organic':        ['organic'],
    'grass_cover':    ['roots', 'root', 'cover'],
    'compaction':     ['compaction'],
    'start_moisture': ['moisture'],
}
REGIONS = list(REGION_NOTES.keys()) + list(ALIASES.keys())
WEATHER = list(WEATHER_EVAP_SHIFT.keys()) + ['dew']
NEGATIONS = ['not', 'no', 'without', "isn't", "wasn't", "doesn't"]
# -----------------------------------------------------------------

TOKEN = re.compile(r"\d+\.?\d*|[a-z']+|[,;]")


def _is_number(t):
    return t[0].isdigit()


def parse(text):
    text = text.lower()
    tokens = TOKEN.findall(text)

    # pitch types (skip a word if "not" appears just before it)
    types = []
    for i, t in enumerate(tokens):
        for kind, words in PITCH_WORDS.items():
            if t in words:
                if any(p in NEGATIONS for p in tokens[max(0, i - 2):i]):
                    continue
                if kind not in types:
                    types.append(kind)

    # soil numbers: pair each soil word with its nearest number
    soil_lookup = {w: k for k, ws in SOIL_WORDS.items() for w in ws}
    pairs = []
    for i, t in enumerate(tokens):
        if t not in soil_lookup:
            continue
        for j, u in enumerate(tokens):
            if not _is_number(u) or abs(i - j) > 4:
                continue
            between = tokens[min(i, j) + 1:max(i, j)]
            if any(b in soil_lookup or b in (',', ';') for b in between):
                continue
            dist = abs(i - j)
            # "30 percent sand": the number belongs to the word that follows "percent",
            # unless the number is already attached to a soil word before it ("clay 55 percent silt 20")
            if j < i and tokens[j + 1:i] == ['percent'] and (j == 0 or tokens[j - 1] not in soil_lookup):
                dist = 0.1
            pairs.append((dist, 0 if j > i else 1, soil_lookup[t], j))
    pairs.sort()
    known, ignored, used = {}, [], set()
    for dist, _, key, j in pairs:
        if key in known or any(k == key for k, _ in ignored) or j in used:
            continue
        used.add(j)
        value = float(tokens[j])
        lo, hi = RANGES[key]
        if lo <= value <= hi:
            known[key] = value
        else:
            ignored.append((key, value))

    regions = []
    for r in REGIONS:
        if re.search(r'\b' + r + r'\b', text):
            name = ALIASES.get(r, r)
            if name not in regions:
                regions.append(name)
    weather = [w for w in WEATHER if re.search(r'\b' + w + r'\b', text)]
    # everyday words: phrases first, then "high grass cover" style descriptions
    ranges, buckets, notes = {}, {}, []
    for phrase, (mapping, why) in PHRASES.items():
        if re.search(r'\b' + re.escape(phrase) + r'\b', text):
            for feature, bucket in mapping.items():
                if feature not in known:
                    ranges[feature] = LEVEL_RANGES[feature][bucket]
                    buckets[feature] = bucket
    level_lookup = {w: b for b, ws in LEVELS.items() for w in ws}
    noun_lookup = {w: f for f, ws in NOUNS.items() for w in ws}
    for i, t in enumerate(tokens):
        f = noun_lookup.get(t)
        if f is None or f in known:
            continue
        hit = None
        for j in range(i - 1, max(-1, i - 4), -1):                 # words just before
            if tokens[j] in (',', ';'):
                break
            if tokens[j] in level_lookup:
                hit = j
                break
        if hit is None:
            for j in range(i + 1, min(len(tokens), i + 4)):          # words just after
                if tokens[j] in (',', ';'):
                    break
                if tokens[j] in level_lookup:
                    hit = j
                    break
        if hit is None:
            if f == 'pre_cracks' and f not in ranges:      # cracks mentioned, no size given
                ranges[f] = LEVEL_RANGES[f]['moderate']
                buckets[f] = 'moderate'
                notes.append('No crack size was given, so the cracks were read as moderate (4-6).')
            continue
        if any(p in NEGATIONS and p != 'no' for p in tokens[max(0, hit - 2):hit]):
            continue
        bucket = level_lookup[tokens[hit]]
        if bucket == 'high' and hit > 0 and tokens[hit - 1] == 'very':
            bucket = 'extreme'
        if f in LEVEL_RANGES:
            ranges[f] = LEVEL_RANGES[f][bucket]
            buckets[f] = bucket

    # rolling: the roller (heavy or light) and the speed set a compaction level; the timing is only noted
    rolling = {}
    roller = None
    for kind, words in ROLL_WORDS.items():
        if any(re.search(r'\b' + re.escape(w) + r'\b', text) for w in words):
            roller = kind
            break
    if roller is None and re.search(r'\b(rolled|rolling|roller)\b', text):
        roller = 'rolled'
    if roller:
        speed = None
        for sp, words in ROLL_SPEED.items():
            if any(re.search(r'\b' + re.escape(w) + r'\b', text) for w in words):
                speed = sp
        when = next((w for w in ROLL_WHEN if re.search(r'\b' + re.escape(w) + r'\b', text)), None)
        idx = LEVEL_ORDER.index(ROLL_BASE[roller])
        if roller != 'none':
            idx += 1 if speed == 'slow' else (-1 if speed == 'fast' else 0)
        bucket = LEVEL_ORDER[max(0, min(len(LEVEL_ORDER) - 1, idx))]
        rolling = dict(roller=roller, speed=speed, when=when, bucket=bucket)
        if 'compaction' not in known and 'compaction' not in ranges:
            ranges['compaction'] = LEVEL_RANGES['compaction'][bucket]
            buckets['compaction'] = bucket
            how = {'over': 'over-rolled', 'none': 'not rolled', 'heavy': 'a heavy roller',
                   'light': 'a light roller', 'rolled': 'rolling'}[roller]
            notes.append('Rolling (%s%s) was read as %s compaction.' % (how, (', ' + speed) if speed else '', bucket))
        if when:
            notes.append('The timing of the rolling (%s) was noted but is not modeled.' % when)

    # time of day
    time = None
    time_text = re.sub(r'\b(last|yesterday|the)\s+(night|evening)\b', ' ', text)   # "rolled last night" is not the match time
    for label, words in TIME_WORDS.items():
        if any(re.search(r'\b' + re.escape(w) + r'\b', time_text) for w in words):
            time = label
            break

    # named grounds, in the order they appear in the sentence
    found = {}
    for gid, g in GROUND_PROFILES.items():
        for name in g['names']:
            m = re.search(r'\b' + re.escape(name) + r'\b', text)
            if m and (gid not in found or m.start() < found[gid]):
                found[gid] = m.start()
    grounds = sorted(found, key=found.get)

    # cities: a city sets the country
    places = []
    for city, reg in CITY_REGION.items():
        if re.search(r'\b' + re.escape(city) + r'\b', text):
            places.append(city)
            if reg not in regions:
                regions.append(reg)

    # month or season
    month = None
    m = re.search(r'\b(' + '|'.join(x for x in MONTHS if x != 'may') + r')\b', text)
    if m:
        month = m.group(1)
    elif re.search(r'\b(?:in|during|of|early|late|mid)\s+may\b', text):
        month = 'may'
    season_word = None
    for sname, words in SEASON_WORDS.items():
        if any(re.search(r'\b' + re.escape(w) + r'\b', text) for w in words):
            season_word = sname
            break

    # match format and level of play
    formats = [f for f, words in FORMATS.items()
               if any(re.search(r'\b' + re.escape(w) + r'\b', text) for w in words)]
    level = [w for w in LEVEL_WORDS if re.search(r'\b' + w + r'\b', text)]
    return dict(types=types, known=known, ignored=ignored, regions=regions, weather=weather,
                grounds=grounds, formats=formats, level=level, time=time,
                places=places, month=month, season_word=season_word, rolling=rolling,
                ranges=ranges, buckets=buckets, notes=notes)