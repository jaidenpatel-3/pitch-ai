"""
predict.py - turns whatever the user knows into day 1-5 predictions with ranges.

Idea (same as the prototype): the user gives whatever they know. Anything they do not
give is filled in by trying 300 plausible values, so the less you know, the wider the
range. What is "plausible" now comes from the research (knowledge.py), not placeholders.
"""
import os
import numpy as np
import pandas as pd
import joblib
from knowledge import REGION_PRIORS, WEATHER_EVAP_SHIFT, ALIASES, GROUND_PROFILES, SEASON_EVAP_SHIFT

FEATURES = ['clay', 'silt', 'sand', 'smectite', 'esp', 'ca_mg', 'organic',
            'grass_cover', 'compaction', 'start_moisture', 'evaporation', 'pre_cracks', 'day']
OUTPUTS = ['pace', 'seam', 'spin', 'variability', 'cracking', 'crumbling']

# Allowed values = the ranges the model was trained on (research tables, Fig 3.1 for India)
RANGES = {
    'clay': (10, 85), 'silt': (5, 80), 'sand': (0, 42), 'smectite': (15, 90),
    'esp': (0.5, 11), 'ca_mg': (0.3, 5), 'organic': (0, 9),
    'grass_cover': (0, 10), 'compaction': (3, 10), 'start_moisture': (3, 9),
    'evaporation': (1, 10), 'pre_cracks': (0, 10),
}

# What is tried when nothing is known: wide for soil, middle-of-the-road for conditions (assumption)
DEFAULT_PRIORS = dict(RANGES)
DEFAULT_PRIORS.update({'organic': (0.5, 5), 'grass_cover': (3, 7), 'compaction': (4, 8),
                       'start_moisture': (4, 8), 'evaporation': (3, 8), 'pre_cracks': (0, 1)})

NATURAL_SD = 0.3     # index points of natural variation (assumption, same as generate_trial.py)
_model = None


def _load():
    global _model
    if _model is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', 'pitch_model.joblib')
        _model = joblib.load(path)
        if _model.get('features') != FEATURES:
            raise SystemExit('\nThe saved model was built by an older version of the code and does not match it.\n'
                             'Rebuild it with these two commands, one at a time:\n'
                             '  python3 generate_trial.py\n'
                             '  python3 train_model.py\n'
                             'If it still says this afterwards, run:  python3 check_setup.py')
    return _model


def canonical_region(region):
    if region is None:
        return None
    region = region.lower()
    return ALIASES.get(region, region)


def predict_range(known=None, implied=None, region=None, weather=None, n=300, seed=1, ground=None, known_ranges=None, season=None):
    """
    known   : numbers the user gave, e.g. {'clay': 40, 'smectite': 30}
    implied : values suggested by a pitch-type word, e.g. {'grass_cover': 8}
    region  : e.g. 'england' (narrows the soil ranges if the research has numbers for it)
    ground  : e.g. 'perth' (narrows them further when the research describes that ground)
    weather : list of weather words (changes how fast the pitch dries)
    Returns days 1-5, each output as (low, typical, high) = 10th, 50th, 90th percentile.
    """
    model = _load()
    known = dict(known or {})
    known_ranges = {k: v for k, v in (known_ranges or {}).items() if k not in known}
    implied = {k: v for k, v in (implied or {}).items() if k not in known}
    weather = list(weather or [])
    region = canonical_region(region)

    priors = dict(DEFAULT_PRIORS)
    region_used = False
    if region in REGION_PRIORS:
        priors.update(REGION_PRIORS[region]['ranges'])
        region_used = True

    ground_used = False
    if ground in GROUND_PROFILES:
        gp = GROUND_PROFILES[ground]
        if not region_used and gp.get('region') in REGION_PRIORS:
            priors.update(REGION_PRIORS[gp['region']]['ranges'])
            region_used = True
        priors.update(gp['ranges'])
        ground_used = bool(gp['ranges'])

    rng = np.random.default_rng(seed)
    cand = n * 40
    cols, status = {}, {}
    for f in FEATURES[:-1]:
        if f in known:
            cols[f], status[f] = np.full(cand, float(known[f])), 'given'
        elif f in known_ranges:
            lo, hi = known_ranges[f]
            cols[f], status[f] = rng.uniform(lo, hi, cand), 'given'
        elif f in implied:
            cols[f], status[f] = np.full(cand, float(implied[f])), 'implied'
        else:
            lo, hi = priors[f]
            cols[f], status[f] = rng.uniform(lo, hi, cand), 'assumed'

    # weather changes how fast the pitch dries
    shift = int(np.clip(sum(WEATHER_EVAP_SHIFT.get(w, 0) for w in weather)
                        + SEASON_EVAP_SHIFT.get(season, 0), -3, 3))
    cols['evaporation'] = np.clip(cols['evaporation'] + shift, 1, 10)

    # clay + silt + sand cannot add up to more than 100%
    total = cols['clay'] + cols['silt'] + cols['sand']
    valid = np.where(total <= 100)[0]
    warnings = []
    if len(valid) < 30:
        warnings.append('Clay + silt + sand add up to more than 100%. Please check those numbers.')
        valid = np.arange(cand)
    idx = valid[:n]
    sample = pd.DataFrame({f: cols[f][idx] for f in FEATURES[:-1]})

    # run the model for each of the five days
    frames = []
    for day in range(1, 6):
        d = sample.copy()
        d['day'] = day
        frames.append(d[FEATURES])
    X = pd.concat(frames, ignore_index=True)
    pred = model['regressor'].predict(X).reshape(5, len(sample), len(OUTPUTS))
    # add the same natural pitch-to-pitch variation used when the training data was made
    pred = np.clip(pred + rng.normal(0, NATURAL_SD, pred.shape), 0, 10)
    kinds = model['classifier'].predict(X).reshape(5, len(sample))
    pct = np.percentile(pred, [10, 50, 90], axis=1)       # shape (3, 5, 6)

    days = {}
    types = {}
    for di in range(5):
        days[di + 1] = {name: (round(float(pct[0, di, j]), 1), round(float(pct[1, di, j]), 1),
                               round(float(pct[2, di, j]), 1)) for j, name in enumerate(OUTPUTS)}
        values, counts = np.unique(kinds[di], return_counts=True)
        types[di + 1] = str(values[np.argmax(counts)])

    effective = {f: float(np.median(sample[f])) for f in FEATURES[:-1]}
    return dict(days=days, types=types, status=status, effective=effective, sample=sample,
                region=region, region_used=region_used, ground=ground, ground_used=ground_used, evaporation_shift=shift,
                warnings=warnings)