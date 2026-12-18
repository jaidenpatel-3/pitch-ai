"""
generate_trial.py - builds data/pitches.csv for training.

How this differs from the placeholder version:
  * Soil and conditions are sampled from the ranges found in the research tables,
    independently of any pitch type (soil -> behavior, not type -> soil).
  * Each simulated pitch is followed through days 1-5, so wear over a match is learned.
  * Outputs come from the research relationships in pitch_rules.py, plus a little noise
    standing in for natural pitch-to-pitch variation (an assumption).
  * The data is SIMULATED from the research rules. It is not field measurements.
    Real-world testing happens separately against data/grounds.csv.
"""
import numpy as np
import pandas as pd
from pitch_rules import evaluate, pitch_type

N_PITCHES = 3000
NOISE_SD = 0.3          # index points of natural variation (assumption)
rng = np.random.default_rng(42)

# ranges taken from the research tables (T1.1, Table 9.5, Table 9.7, Figs 3.1 / 7.7)
# Fig 3.1 shows Indian pitches with clay as low as 13%, silt up to 79%, sand up to 42%,
# so the sampling range is wide. Real soils add up to roughly 85-100% (Tables 9.5, 9.7),
# so draws whose clay + silt + sand falls outside 80-100% are rejected.
n = N_PITCHES
cand = 25 * n
c_clay, c_silt, c_sand = rng.uniform(10, 85, cand), rng.uniform(5, 80, cand), rng.uniform(0, 42, cand)
total = c_clay + c_silt + c_sand
keep = np.where((total >= 80) & (total <= 100))[0][:n]
clay, silt, sand = c_clay[keep], c_silt[keep], c_sand[keep]
n = len(keep)

soil = pd.DataFrame({
    'clay': clay, 'silt': silt, 'sand': sand,
    'smectite': rng.uniform(15, 90, n),           # % smectite (Table 9.5 range 20 to >80)
    'esp': rng.uniform(0.5, 11, n),               # exchangeable sodium % (0.6 to 10.6)
    'ca_mg': np.exp(rng.uniform(np.log(0.3), np.log(5), n)),   # Ca/Mg ratio (0.3 to 5)
    'organic': rng.triangular(0, 2.5, 9, n),      # % (0 to 9 in Figs 7.6 / 7.7; most pitches near or under 5)
    'grass_cover': rng.uniform(0, 10, n),         # 0 = shaved, 10 = thick green cover
    'compaction': rng.uniform(3, 10, n),          # rolling / dry density index
    'start_moisture': rng.uniform(3, 9, n),       # day-1 moisture index
    'evaporation': rng.uniform(1, 10, n),         # climate: 1 cool and damp, 10 hot and dry
    'pre_cracks': rng.triangular(0, 0.5, 10, n),  # visible cracks before play: 0 none, 10 extreme (most pitches have few)
})
soil.insert(0, 'pitch_id', np.arange(n))

# follow every pitch through the five days
df = soil.loc[soil.index.repeat(5)].reset_index(drop=True)
df['day'] = np.tile(np.arange(1, 6), n)

out = evaluate(*[df[c].to_numpy() for c in
                 ['clay', 'silt', 'sand', 'smectite', 'esp', 'ca_mg', 'organic',
                  'grass_cover', 'compaction', 'start_moisture', 'evaporation', 'pre_cracks', 'day']])
for name, vals in out.items():
    df[name] = np.clip(vals + rng.normal(0, NOISE_SD, len(df)), 0, 10)

df['pitch_type'] = pitch_type(df['pace'], df['seam'], df['spin'], df['variability'], df['cracking'])

df.round(3).to_csv('data/pitches.csv', index=False)
print(f"{n} simulated pitches x 5 days = {len(df)} rows -> data/pitches.csv")
print(df.groupby('day')[['pace', 'seam', 'spin', 'variability', 'cracking', 'crumbling']]
        .mean().round(2))
print(df['pitch_type'].value_counts())