"""
train_model.py - trains the pitch model and tests it two ways.

TEST 1 (held-out simulated pitches): checks the model learned the research rules.
         Pitches in the test set were never seen in training (split by pitch, not by row).
TEST 2 (real grounds, data/grounds.csv): checks the model against what the sources say
         about real grounds with measured soil. This is the test that matters for the science.
"""
import os
import itertools
import numpy as np
import pandas as pd
import joblib
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import r2_score, accuracy_score, classification_report
from pitch_rules import evaluate

# size of the saved model: more trees and smaller leaves are a little more precise but make a bigger file
N_TREES, MIN_LEAF = 120, 6

FEATURES = ['clay', 'silt', 'sand', 'smectite', 'esp', 'ca_mg', 'organic',
            'grass_cover', 'compaction', 'start_moisture', 'evaporation', 'pre_cracks', 'day']
TARGETS = ['pace', 'seam', 'spin', 'variability', 'cracking', 'crumbling']

df = pd.read_csv('data/pitches.csv')
X, Y, label = df[FEATURES], df[TARGETS], df['pitch_type']

split = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
train_idx, test_idx = next(split.split(X, Y, groups=df['pitch_id']))
Xtr, Xte, Ytr, Yte = X.iloc[train_idx], X.iloc[test_idx], Y.iloc[train_idx], Y.iloc[test_idx]
ltr, lte = label.iloc[train_idx], label.iloc[test_idx]

reg = RandomForestRegressor(n_estimators=N_TREES, min_samples_leaf=MIN_LEAF, n_jobs=-1, random_state=42)
reg.fit(Xtr, Ytr)
clf = RandomForestClassifier(n_estimators=N_TREES, min_samples_leaf=MIN_LEAF, n_jobs=-1, random_state=42,
                             class_weight='balanced')
clf.fit(Xtr, ltr)

print('=' * 70)
print('TEST 1 - held-out simulated pitches (does it learn the research rules?)')
print('=' * 70)
pred = reg.predict(Xte)
for i, t in enumerate(TARGETS):
    print(f'  {t:<12} R2 = {r2_score(Yte[t], pred[:, i]):.3f}')
print(f'  pitch_type   accuracy = {accuracy_score(lte, clf.predict(Xte)):.3f}')
print(classification_report(lte, clf.predict(Xte), digits=2))

print('Which inputs drive each output (feature importance)')
imp = pd.DataFrame({t: RandomForestRegressor(n_estimators=150, min_samples_leaf=3, n_jobs=-1,
                    random_state=42).fit(Xtr, Ytr[t]).feature_importances_ for t in TARGETS},
                   index=FEATURES).round(3)
print(imp.to_string())

# ---------------------------------------------------------------- real-ground test
print('\n' + '=' * 70)
print('TEST 2 - real grounds (does it agree with what the sources say?)')
print('=' * 70)
g = pd.read_csv('data/grounds.csv')
rows = []
for _, r in g.iterrows():
    days = pd.DataFrame({c: [r[c]] * 5 for c in FEATURES if c != 'day'})
    days['day'] = [1, 2, 3, 4, 5]
    p = pd.DataFrame(reg.predict(days[FEATURES]), columns=TARGETS)
    rule = pd.DataFrame(evaluate(*[days[c].to_numpy() for c in FEATURES]))
    rows.append(dict(ground=r['ground'],
                     pred_pace_peak=p['pace'].max(), rule_pace_peak=rule['pace'].max(),
                     pred_spin_late=p['spin'].iloc[3:].mean(), rule_spin_late=rule['spin'].iloc[3:].mean(),
                     pred_cracking_late=p['cracking'].iloc[4], rule_cracking_late=rule['cracking'].iloc[4],
                     pred_seam_early=p['seam'].iloc[0], rule_seam_early=rule['seam'].iloc[0]))
res = pd.DataFrame(rows).round(2)
os.makedirs('results', exist_ok=True)
res.to_csv('results/ground_predictions.csv', index=False)
print(res[['ground', 'pred_pace_peak', 'pred_spin_late', 'pred_cracking_late', 'pred_seam_early']]
      .to_string(index=False))

checks = [('pace_peak', 'exp_pace_peak', 'pred_pace_peak'),
          ('spin_late', 'exp_spin_late', 'pred_spin_late'),
          ('cracking_late', 'exp_cracking_late', 'pred_cracking_late')]
def agreement(exp, pred):
    d = pd.DataFrame({'e': exp, 'p': pred}).dropna()
    pairs = [(a, b) for a, b in itertools.combinations(d.index, 2) if d.e[a] != d.e[b]]
    ok = sum(np.sign(d.p[a] - d.p[b]) == np.sign(d.e[a] - d.e[b]) for a, b in pairs)
    rho = spearmanr(d.e, d.p)[0] if d.e.nunique() > 1 else float('nan')
    return len(d), ok, len(pairs), rho

print('\nAgreement with the sources (ordering of grounds, not exact values)')
print('  ML model = the trained model; rules only = the research rules without ML')
for name, exp_col, pred_col in checks:
    n, ok, tot, rho = agreement(g[exp_col], res[pred_col])
    n2, ok2, tot2, rho2 = agreement(g[exp_col], res[pred_col.replace('pred_', 'rule_')])
    print(f'  {name:<14} grounds={n}  ML model: {ok}/{tot} pairs, rho={rho:.2f}   '
          f'rules only: {ok2}/{tot2} pairs, rho={rho2:.2f}')
print('  seam_early: every ground with a seam note is "high", so ordering cannot be tested.')

# TEST 3: the management inputs (grass, compaction, moisture, organic, climate shift) are
# not in the soil tables, so grounds use shared defaults. Does the ordering survive other defaults?
print('\nTEST 3 - sensitivity to the assumed defaults (200 random sets, same for all grounds)')
rs = np.random.default_rng(7)
score = {name: [] for name, _, _ in checks}
for _ in range(200):
    gg = g.copy()
    gg['grass_cover'] = rs.uniform(3, 7)
    gg['compaction'] = rs.uniform(4, 8)
    gg['start_moisture'] = rs.uniform(4, 8)
    gg['organic'] = rs.uniform(1, 5)
    gg['evaporation'] = (gg['evaporation'] + rs.uniform(-1.5, 1.5)).clip(1, 10)
    P = []
    for _, r in gg.iterrows():
        dd = pd.DataFrame({c: [r[c]] * 5 for c in FEATURES if c != 'day'})
        dd['day'] = [1, 2, 3, 4, 5]
        P.append(pd.DataFrame(reg.predict(dd[FEATURES]), columns=TARGETS))
    sim = pd.DataFrame({'pred_pace_peak': [p['pace'].max() for p in P],
                        'pred_spin_late': [p['spin'].iloc[3:].mean() for p in P],
                        'pred_cracking_late': [p['cracking'].iloc[4] for p in P]})
    for name, exp_col, pred_col in checks:
        _, ok, tot, _ = agreement(g[exp_col], sim[pred_col])
        score[name].append(ok / tot)
for name in score:
    s_ = np.array(score[name])
    print(f'  {name:<14} share of pairs ordered correctly: mean {s_.mean():.2f}, worst {s_.min():.2f}, best {s_.max():.2f}')

os.makedirs('models', exist_ok=True)
joblib.dump({'regressor': reg, 'classifier': clf, 'features': FEATURES, 'targets': TARGETS},
            'models/pitch_model.joblib', compress=3)
print('\nmodel file size: %.1f MB' % (os.path.getsize('models/pitch_model.joblib') / 1e6))
print('saved models/pitch_model.joblib and results/ground_predictions.csv')