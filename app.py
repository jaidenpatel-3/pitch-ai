"""
app.py - the Pitch Condition Predictor as a web page.
Run it locally with:  streamlit run app.py
"""
import os
import re
import subprocess
import sys

import streamlit as st
import plotly.graph_objects as go

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)                      # so data/ and models/ are found wherever Streamlit starts from
if HERE not in sys.path:
    sys.path.insert(0, HERE)

st.set_page_config(page_title='Pitch Condition Predictor', page_icon='🏏', layout='wide')

# the API key can come from the host's secrets (Streamlit Cloud) or from an environment variable
try:
    if 'ANTHROPIC_API_KEY' in st.secrets:
        os.environ['ANTHROPIC_API_KEY'] = st.secrets['ANTHROPIC_API_KEY']
except Exception:
    pass

MAX_AI_PER_SESSION = 15            # Claude-assisted predictions one visitor can run
MAX_AI_TOTAL = 500                 # across everyone, until the app restarts (protects your credit)

EXAMPLES = [
    "I'm a curator preparing for a Test match at Perth in December. It's going to be hot and sunny, and we're starting in the afternoon.",
    "We're playing a T20 at Eden Gardens in April, under the lights. There's a lot of dew expected tonight.",
    "I'm coaching a Test match in Manchester in May. The pitch is grassy with high moisture, and it's overcast this morning.",
    "We have a Test in Mumbai in July. The soil is red, there is hardly any grass on the surface, and it's very humid.",
    "The pitch has cracks running across it, but it also has a lot of grass on it.",
]
COLORS = {'minimal': 'rgba(150,150,150,0.18)', 'low': 'rgba(90,150,230,0.28)', 'moderate': 'rgba(240,200,60,0.38)',
          'high': 'rgba(240,140,40,0.42)', 'extreme': 'rgba(220,60,60,0.45)'}
SOURCE_TAG = re.compile(r'\s*\((?:B\d|CD|USER|ICC template|T\d+\.\d+|Fig [\d.]+)(?:,\s*(?:B\d|CD|USER|ICC template|T\d+\.\d+|Fig [\d.]+))*\)')


@st.cache_resource(show_spinner='Setting up the prediction model (first start only, about a minute)...')
def ensure_model():
    """Load the saved model. If it is missing or will not load on this machine, rebuild it."""
    import predict
    try:
        predict._load()
    except (Exception, SystemExit):
        predict._model = None
        for script in ('generate_trial.py', 'train_model.py'):
            subprocess.run([sys.executable, script], check=True, cwd=HERE, capture_output=True)
        predict._model = None
        predict._load()
    return True


@st.cache_resource
def usage():
    return {'total': 0}


ensure_model()
import ai_layer      # noqa: E402  (after the key is in place)
import engine        # noqa: E402

# ------------------------------------------------------------------------------------------------
# sidebar
# ------------------------------------------------------------------------------------------------
with st.sidebar:
    st.header('How to use it')
    st.markdown(
        '1. Describe the pitch in your own words, with numbers, descriptions, or both.\n'
        '2. Add the match details you know (optional).\n'
        '3. Press **Predict**.\n\n'
        'Descriptive words are read on a scale: low (1-3), moderate (4-6), high (7-8), extreme (9-10).')
    claude_ready = ai_layer.available()
    use_ai = st.toggle('Use Claude to read my description and write the summary', value=claude_ready,
                       disabled=not claude_ready)
    if not claude_ready:
        st.caption('Claude is not connected here, so a simpler keyword reader is used.')
    show_sources = st.toggle('Show research source codes', value=False)
    st.divider()
    st.subheader('Reading the scores')
    st.caption('Every row is a 0-10 scale (0 = none, 10 = extreme). Words follow the same scale: minimal (0), '
               'low (1-3), moderate (4-6), high (7-8), extreme (9-10).')
    for w, c in COLORS.items():
        st.markdown('<span style="background:%s;padding:2px 10px;border-radius:6px">%s</span>' % (c, w),
                    unsafe_allow_html=True)
    with st.expander('What this tool is built on, and its limits'):
        st.markdown(
            '- Rules from a research review of Test pitches, mostly international-level.\n'
            '- Real soil data from various grounds; other places use country-level ranges.\n'
            '- Scores are **relative estimates**, not measurements, and are not match results.\n'
            '- Not modeled: boundary size, wind, slopes, the ball, the opposition, and team strengths.\n'
            '- At club, school, or amateur level, treat the estimates as less reliable.')

# ------------------------------------------------------------------------------------------------
# input
# ------------------------------------------------------------------------------------------------
st.title('Pitch Condition Predictor')
st.write('Describe a cricket pitch and the conditions. You get day-by-day predictions, a toss and batting plan, '
         'and the science behind them.')


def load_example():
    choice = st.session_state.get('example')
    if choice and choice != 'Choose an example...':
        st.session_state['desc'] = choice


st.selectbox('Try an example', ['Choose an example...'] + EXAMPLES, key='example', on_change=load_example)

with st.form('inputs'):
    st.text_area('Describe the pitch and the match', key='desc', height=110,
                 placeholder='For example: a grassy pitch in Manchester in May, overcast this morning, rolled with a heavy roller last night.')
    with st.expander('Add details (optional)'):
        c1, c2, c3 = st.columns(3)
        location = c1.text_input('Where is the match?', placeholder='a ground, city, or country')
        fmt_choice = c2.selectbox('Format', ['', 'Test', 'ODI, T20, or a league match (such as the IPL)'])
        time_choice = c3.selectbox('Time of day', ['', 'Morning', 'Afternoon', 'Evening', 'Night'])
        c4, c5 = st.columns(2)
        season_text = c4.text_input('Month or season', placeholder='for example March, summer, or monsoon')
        weather_text = c5.text_input('Weather', placeholder='for example hot, sunny, overcast, humid, or damp')
        extra_text = st.text_area('Anything else you know', height=80,
                                  placeholder='for example: wide cracks, heavy roller this morning, clay 55')
    submitted = st.form_submit_button('Predict', type='primary')

if submitted:
    desc = st.session_state.get('desc', '')
    fmt_text = {'': '', 'Test': 'Test'}.get(fmt_choice, 'T20')
    if not any([desc.strip(), location.strip(), fmt_text, time_choice, season_text.strip(), weather_text.strip(),
                extra_text.strip()]):
        st.warning('Describe the pitch or add at least one detail first.')
    else:
        run_ai = use_ai and claude_ready
        note = None
        if run_ai:
            if st.session_state.get('ai_runs', 0) >= MAX_AI_PER_SESSION or usage()['total'] >= MAX_AI_TOTAL:
                run_ai = False
                note = 'The limit for Claude-assisted predictions has been reached, so the keyword reader was used.'
            else:
                st.session_state['ai_runs'] = st.session_state.get('ai_runs', 0) + 1
                usage()['total'] += 1
        with st.spinner('Reading your description and predicting...'):
            res = engine.analyze(desc, location, fmt_text, time_choice.lower(), season_text, weather_text,
                                 extra_text, use_ai=run_ai)
        if note:
            res['status'].append(note)
        st.session_state['res'] = res


# ------------------------------------------------------------------------------------------------
# results
# ------------------------------------------------------------------------------------------------
def with_source(text, source):
    return '%s *(%s)*' % (text, source) if (show_sources and source) else text


def table_html(res):
    days = res['days_shown']
    h = ['<table style="width:100%;border-collapse:separate;border-spacing:5px;font-size:0.95rem"><tr><th></th>']
    h += ['<th style="text-align:center">Day %d</th>' % d for d in days] + ['</tr>']
    for row in res['table']:
        h.append('<tr><td style="vertical-align:middle"><b>%s</b><br><span style="font-size:0.78rem;opacity:.7">%s</span></td>'
                 % (row['name'], row['meaning']))
        for c in row['cells']:
            h.append('<td style="background:%s;text-align:center;border-radius:8px;padding:8px">%s<br><b>%.1f</b></td>'
                     % (COLORS[c['band']], c['word'], c['mid']))
        h.append('</tr>')
    h.append('<tr><td><b>Likely pitch type</b></td>' + ''.join(
        '<td style="text-align:center;opacity:.85">%s</td>' % t for t in res['types']) + '</tr></table>')
    return ''.join(h)


def chart(res, focus):
    fig = go.Figure()
    days = [c['day'] for c in res['table'][0]['cells']]
    for row in res['table']:
        on = row['name'] == focus
        fig.add_trace(go.Scatter(x=days, y=[c['mid'] for c in row['cells']], mode='lines+markers', name=row['name'],
                                 line=dict(width=4 if on else 2), opacity=1 if on else 0.5))
        if on:
            fig.add_trace(go.Scatter(x=days + days[::-1],
                                     y=[c['high'] for c in row['cells']] + [c['low'] for c in row['cells']][::-1],
                                     fill='toself', line=dict(width=0), name=row['name'] + ' range',
                                     hoverinfo='skip', opacity=0.18))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(range=[0, 10], title='Score (0 to 10)'),
                      xaxis=dict(title='Day of the match', dtick=1), legend=dict(orientation='h', y=-0.25))
    return fig


res = st.session_state.get('res')
if res:
    st.divider()
    for msg in res['status']:
        st.info(msg)
    for msg in res['warnings']:
        st.warning(msg)

    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader('What I understood')
        if res['understood']:
            st.markdown('\n'.join('- **%s:** %s' % (a, b) for a, b in res['understood']))
        else:
            st.caption('Nothing specific, so everything was estimated across plausible values.')
        for n in res['notes']:
            st.caption(n)
        if res['not_modeled']:
            st.info('Noted but not modeled: ' + '; '.join(res['not_modeled']) + '.')
        if res['assumed']:
            st.caption('Estimated across plausible values: ' + ', '.join(res['assumed']) + '.')
    with c2:
        if res['summary']:
            st.subheader('In short')
            st.write(res['summary'])
        elif res['summary_status']:
            st.caption(res['summary_status'])

    tabs = st.tabs(['Day by day', 'Toss and batting', 'Why it behaves this way', 'Check the pitch', 'About'])

    with tabs[0]:
        if res['format_note']:
            st.caption(res['format_note'])
        st.markdown(table_html(res), unsafe_allow_html=True)
        st.caption('The word is the band for the best single estimate, and the bold number is that estimate. '
                   'A pair such as "moderate-high" means it could fall in either band, because some details were not given.')
        focus = st.selectbox('Show the range for', [r['name'] for r in res['table']])
        try:
            st.plotly_chart(chart(res, focus), width='stretch')
        except TypeError:
            st.plotly_chart(chart(res, focus), use_container_width=True)

    with tabs[1]:
        t = res['toss']
        st.subheader('Toss')
        a, b = st.columns(2)
        with a:
            st.markdown('**Points toward batting first**')
            for text, src in t['bat']:
                st.markdown('- ' + with_source(text, src))
            if not t['bat']:
                st.caption('Nothing in the research points this way for these conditions.')
        with b:
            st.markdown('**Points toward bowling first**')
            for text, src in t['bowl']:
                st.markdown('- ' + with_source(text, src))
            if not t['bowl']:
                st.caption('Nothing in the research points this way for these conditions.')
        if t['bat'] and t['bowl']:
            st.info('The research gives arguments both ways here and does not rank them.')
        elif not t['bat'] and not t['bowl'] and not t['neutral']:
            st.info('The research gives no strong toss signal for these conditions.')
        if t['neutral']:
            st.markdown('**Depends on the conditions**')
            for text, src in t['neutral']:
                st.markdown('- ' + with_source(text, src))
        st.caption(with_source(*t['general']))
        if res['plan']:
            st.subheader('Batting plan')
            for text, src in res['plan']:
                st.markdown('- ' + with_source(text, src))
        if res['balance']:
            st.subheader('Team balance')
            for text, src in res['balance']:
                st.markdown('- ' + with_source(text, src))

    with tabs[2]:
        if res['why']:
            st.subheader('Key factors')
            for text, src in res['why']:
                st.markdown('- ' + with_source(text, src))
        if res['expect']:
            st.subheader('What to expect')
            for text, src in res['expect']:
                st.markdown('- ' + with_source(text, src))
        if not res['why'] and not res['expect']:
            st.caption('Add more detail about the soil, grass, or weather to see the science behind the prediction.')

    with tabs[3]:
        if res['cues']:
            st.write('To sharpen this estimate, check the pitch itself, then add what you find above.')
            for text, src in res['cues']:
                st.markdown('- ' + with_source(text, src))
        else:
            st.caption('You already gave the details these checks would add.')

    with tabs[4]:
        if res['about']:
            st.subheader('About ' + res['about']['title'])
            st.write(res['about']['note'] if show_sources else SOURCE_TAG.sub('', res['about']['note']))
            if res['about']['basis']:
                st.caption('Soil data: ' + res['about']['basis'] + '.')
        if res['season_note']:
            st.write(res['season_note'] if show_sources else SOURCE_TAG.sub('', res['season_note']))
        if res['level_note']:
            st.warning(res['level_note'])
        if not res['about'] and not res['season_note'] and not res['level_note']:
            st.caption('Name a ground or a country to see what the research says about it.')

    st.caption('Ranges reflect the inputs not provided only. Scores are relative model estimates, not measurements of an actual pitch.')