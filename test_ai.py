"""
test_ai.py - tests the Claude layer WITHOUT an API key, using a stand-in for Claude.
Run it with:  python3 test_ai.py
"""
import json
import os
import runpy
from types import SimpleNamespace
import builtins
import io
import contextlib

import ai_layer

results = []


def check(name, ok):
    ok = bool(ok)
    results.append(ok)
    print('PASS' if ok else 'FAIL', '-', name)


class FakeClient:
    """Pretends to be Claude. Reading calls (they carry a schema) get read_json; writing calls get the next summary."""
    def __init__(self, read_json, summaries):
        self.read_json, self.summaries, self.calls = read_json, list(summaries), []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        self.calls.append(kw)
        text = json.dumps(self.read_json) if 'extra_body' in kw else self.summaries.pop(0)
        return SimpleNamespace(content=[SimpleNamespace(type='thinking', text='ignored'),
                                        SimpleNamespace(type='text', text=text)])


BLANK = dict(numbers=[], levels=[], pitch_words=[], ground='none', country='none', place='', format='none',
             time_of_day='none', month='none', season='none', weather=[], amateur_level=False, roller='not_stated',
             roller_speed='not_stated', rolled_when='', not_modeled=[])

# 1. reading: a messy sentence becomes the same fields the keyword reader fills
data = dict(BLANK, levels=[dict(input='grass_cover', level='high')], country='india', place='ahmedabad',
            roller='heavy', rolled_when='this morning', not_modeled=['short boundaries'])
ai_layer.CLIENT = FakeClient(data, [])
info = ai_layer.read_description('Teh pich at Ahmedabad is rolld with a hevy roller this morning, grass is thick, boundaries are short')
check('Claude reading fills the same fields: country, grass level, and the roller becomes compaction',
      info['regions'] == ['india'] and info['ranges'].get('grass_cover') == (7, 8)
      and info['ranges'].get('compaction') == (7, 8))
check('the time the pitch was rolled is kept apart from the match time',
      info['time'] is None and info['rolling'].get('when') == 'this morning')
check('conditions the tool does not model are reported back',
      info['not_modeled'] == ['short boundaries'])
sent = ai_layer.CLIENT.calls[0]
check('the request carries the JSON schema and leaves temperature alone',
      sent['extra_body']['output_config']['format']['type'] == 'json_schema' and 'temperature' not in sent)

# 2. numbers and the pitch words come through
data = dict(BLANK, numbers=[dict(input='clay', value=55)], pitch_words=['grassy'], format='limited',
            time_of_day='evening', month='april', ground='eden_gardens')
ai_layer.CLIENT = FakeClient(data, [])
info = ai_layer.read_description('x')
check('numbers, pitch words, format, time, month, and ground all come through',
      info['known'].get('clay') == 55.0 and info['types'] == ['grassy'] and info['formats'] == ['limited']
      and info['time'] == 'evening' and info['month'] == 'april' and info['grounds'] == ['eden_gardens'])

# 3. the summary check: a number that is not in the facts is rejected, then retried
facts = 'Day 1: pace moderate (5.1)\nScores run from 0 to 10.'
ai_layer.CLIENT = FakeClient(BLANK, ['Pace is 5.1 now but will reach 8.9 later.', 'Pace is moderate at 5.1 on a 0 to 10 scale.'])
out = ai_layer.write_summary(facts)
check('a summary with an invented number is rejected and rewritten', out == 'Pace is moderate at 5.1 on a 0 to 10 scale.'
      and len(ai_layer.CLIENT.calls) == 2)
ai_layer.CLIENT = FakeClient(BLANK, ['It will reach 8.9.', 'It will reach 7.7.'])
check('if the retry also invents a number, no summary is shown', ai_layer.write_summary(facts) is None)

# 4. without a key or stand-in, Claude is reported as unavailable
ai_layer.CLIENT = None
saved = os.environ.pop('ANTHROPIC_API_KEY', None)
check('no key means the Claude layer is off (the keyword reader takes over)', ai_layer.available() is False)
if saved:
    os.environ['ANTHROPIC_API_KEY'] = saved

# 5. the whole tool with the stand-in: an understood description, a not-modeled note, and a summary
data = dict(BLANK, levels=[dict(input='grass_cover', level='high')], country='england', format='test',
            time_of_day='morning', month='may', weather=['overcast'], pitch_words=['grassy'],
            not_modeled=['a slope'])
summary = ('The pitch is grassy and it is overcast in the morning. Scores are relative estimates, '
           'not measurements, on a 0 to 10 scale.')
ai_layer.CLIENT = FakeClient(data, [summary])
feed = iter(['It is a grassy pitch in England on an overcast May morning with a slope', '', '', '', '', '', '', ''])
original_input = builtins.input
builtins.input = lambda prompt='': next(feed, '')
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        runpy.run_path('chat.py')
finally:
    builtins.input = original_input
out = buf.getvalue()
check('the full tool shows that Claude is connected, the not-modeled note, and the written summary',
      'Claude is connected' in out and 'Noted but not modeled: a slope' in out and 'In short:' in out)
check('the tool still shows the table and the toss section alongside the summary',
      'Pace and bounce' in out and 'Toss:' in out)

print('\n%d of %d checks passed' % (sum(results), len(results)))