"""
check_setup.py - checks that every file in the folder is the current version and that the saved
model matches the code. Run it with:  python3 check_setup.py
"""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
os.chdir(here)

# each file must contain this marker text, which only the current version has
MARKERS = {
    'pitch_rules.py': 'pre_cracks',
    'generate_trial.py': 'pre_cracks',
    'train_model.py': 'pre_cracks',
    'predict.py': 'pre_cracks',
    'knowledge.py': 'TEAM_BALANCE',
    'parser.py': 'rolling',
    'explain.py': 'skip=()',
    'playbook.py': 'team_balance',
    'chat.py': 'team_balance',
    'ai_layer.py': 'read_description',
    'test_trial.py': 'rolling_lines',
}
problems = []

for name, marker in MARKERS.items():
    if not os.path.exists(name):
        problems.append('MISSING: %s. Upload it into this folder.' % name)
    elif marker not in open(name).read():
        problems.append('OUT OF DATE: %s. Replace it with the newest version.' % name)

if not os.path.exists('data/grounds.csv'):
    problems.append('MISSING: data/grounds.csv. Upload it into the data folder.')
elif 'pre_cracks' not in open('data/grounds.csv').readline():
    problems.append('OUT OF DATE: data/grounds.csv. Replace it with the newest version (it goes in the data folder).')

if not problems:
    try:
        import joblib
        from predict import FEATURES
        if not os.path.exists('models/pitch_model.joblib'):
            problems.append('NO MODEL YET: run  python3 generate_trial.py  and then  python3 train_model.py')
        elif joblib.load('models/pitch_model.joblib').get('features') != FEATURES:
            problems.append('THE SAVED MODEL IS OLD: run  python3 generate_trial.py  and then  python3 train_model.py')
    except SystemExit:
        pass
    except Exception as e:                      # keep the check friendly rather than crashing
        problems.append('Could not check the model (%s).' % e)

if problems:
    print('Found %d thing(s) to fix:\n' % len(problems))
    for p in problems:
        print(' -', p)
    print('\nFix the files first, then rebuild the model if asked, then run this check again.')
    sys.exit(1)
print('Everything is current, and the saved model matches the code.')
if os.environ.get('ANTHROPIC_API_KEY'):
    print('Claude key: found, so the Claude layer will be used.')
else:
    print('Claude key: not found, so the simpler keyword reader will be used (see the setup steps for the key).')
print('You can run:  python3 chat.py')