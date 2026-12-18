"""
knowledge.py - everything the tool "knows" from the research, in one place.

EDIT THIS FILE as new research arrives. Each entry carries a source tag:
  ICC = ICC ideal 5-day template      B3 / B9 = book chapters 3 / 9
  T1.1 / T4.7 / T7.1 = book tables    Fig 7.4 = book figure
  CD = The Cricket Daily series       USER = your own reasoning (needs a source)
Sizes of numbers marked (assumption) are modeling choices, not measurements.
"""

# ---------------------------------------------------------------------------------------
# 1. What a pitch-type word implies about the pitch's condition.
#    Definitions come from the notes (Lokhande et al.). The index values are an assumption.
#    Scales: grass_cover 0-10, compaction 0-10, start_moisture 0-10.
# ---------------------------------------------------------------------------------------
STYLE_DEFAULTS = {
    'grassy': {'grass_cover': 8, 'start_moisture': 7},   # "substantial grass cover"
    'flat':   {'grass_cover': 2},                         # "minimal grass or cracks"
    'hard':   {'compaction': 9},                          # "a compacted surface"
    'plain':  {},                                         # "neutral" - nothing implied
    'soft':   {'compaction': 3},                          # "softer, less compacted"
}

# warn when numbers the user typed contradict the word they used:
# (word, input, 'above' or 'below', limit, warning)
STYLE_CHECKS = [
    ('grassy', 'grass_cover', 'below', 4, 'You said grassy but described a low grass cover.'),
    ('flat', 'grass_cover', 'above', 6, 'You said flat (little grass) but described a high grass cover.'),
    ('hard', 'compaction', 'below', 5, 'You said hard but described a low compaction.'),
    ('soft', 'compaction', 'above', 7, 'You said soft but described a high compaction.'),
]

# ---------------------------------------------------------------------------------------
# 2. Typical soil and climate ranges per region (used when the user gives a region but
#    not the numbers). Each range is (low, high).
# ---------------------------------------------------------------------------------------
REGION_PRIORS = {
    'australia': {
        'ranges': {'clay': (47, 82), 'silt': (6, 16), 'sand': (2, 28), 'smectite': (40, 85),
                   'esp': (0.6, 8.9), 'ca_mg': (0.5, 5), 'evaporation': (7, 9)},
        'source': 'Table 9.5 (Adelaide, Brisbane, MCG, Perth, SCG; 1980s data). Climate range is an assumption from the hot, dry description (B9, CD).'},
    'south africa': {
        'ranges': {'clay': (47, 57), 'silt': (31, 41), 'sand': (7, 17), 'smectite': (75, 85),
                   'evaporation': (7, 9)},
        'source': 'Fig 9.51 averages (52% clay, 36% silt, 12% sand, 81% smectite); the plus-or-minus 5 band is an assumption.'},
    'england': {
        'ranges': {'clay': (30, 47), 'silt': (24, 43), 'sand': (27, 36), 'smectite': (40, 50),
                   'evaporation': (2, 4)},
        'source': 'Tables 9.7 and 9.8, Fig 9.54 (smectite derived from illite/smectite share x smectite layers). Climate range is an assumption from the cool, damp description (B9, CD).'},
    'new zealand': {
        'ranges': {'clay': (30, 47), 'silt': (24, 43), 'sand': (27, 36), 'smectite': (40, 50),
                   'evaporation': (2, 4)},
        'source': 'Borrowed from England because the notes describe both as cool, damp, mixed loams. Lower confidence.'},
    'india': {
        'ranges': {'clay': (13, 71), 'silt': (14, 79), 'sand': (0, 42), 'smectite': (15, 75),
                   'evaporation': (7, 9)},
        'source': 'Fig 3.1 (30 associations, Singh 2007). Smectite range is an assumption between kaolinitic Wankhede and 73% smectitic Jharkhand. India is very mixed, so ranges are wide.'},
}

ALIASES = {'uk': 'england', 'britain': 'england', 'nz': 'new zealand', 'emirates': 'uae'}

# Regions with notes but no soil numbers in the research: shown to the user, not used in the prediction.
REGION_NOTES = {
    'australia': 'Hard, fast, true bounce from smectite clay baked in a hot, dry climate. Perth and Brisbane are fastest; Adelaide and the SCG help spin most (B9, CD).',
    'south africa': 'Like Australia but with more lateral movement and less bounce because of higher silt; very little help for spinners (B9).',
    'england': 'Cool, damp climate and loamy soil keep pitches slow and low, with movement off the seam and through the air (B9, CD).',
    'new zealand': 'Cool and damp like England: lush grass, early seam movement, pitches that flatten as they dry (B9).',
    'india': 'Dry, low, gripping pitches that often turn from day 1. Red kaolinitic soil crumbles early; black smectitic soil holds together longer. Cuttack is an exception with wide cracks and extra pace (B3, B9, CD).',
    'pakistan': 'Flat and dry: a batting paradise in winter and helpful to spinners in summer; known for reverse swing (B9, CD).',
    'bangladesh': 'Low and slow, dry and shorn of grass, with grip and turn for spinners (about 75% of Test wickets). Dark river-deposited clay; little grass root means the soil crumbles (B9, CD, USER).',  # internal note: the sponge-like subsurface moisture idea still needs a source (USER)
    'sri lanka': 'Dusty and shorn of grass; flat with little bounce; rain makes it sticky and tropical humidity wears bowlers down; pitches break up fast (B9, CD).',
    'uae': 'Dry and batting-friendly on sandy Gulf soils: not very hard, some grass, and cracks arrive very late (B9).',
    'west indies': 'Balanced pitches. The once-famous pace tracks have slowed and flattened, helping spinners under the daytime heat (B9, CD).',
    'usa': 'No regional pitch-soil data is available for this region yet.',
    'america': 'No regional pitch-soil data is available for this region yet.',
}

# how weather words change how fast the pitch dries (shift on the 1-10 climate scale, assumption)
WEATHER_EVAP_SHIFT = {
    'hot': +2, 'sunny': +2, 'dry': +2,                       # heat dries and hardens the surface (CD)
    'cold': -2, 'overcast': -2, 'cloudy': -2, 'damp': -2,    # cool, damp air dries clay slowly (B9, CD)
    'wet': -2, 'rain': -2, 'rainy': -2, 'humid': -1,
}

# ---------------------------------------------------------------------------------------
# 3. Why it behaves that way. Shown when the condition is true.
#    when = (input, '>=' or '<=', limit);  outcome = which science element it supports.
# ---------------------------------------------------------------------------------------
RELATIONSHIPS = [
    dict(id='smectite_high', when=('smectite', '>=', 60), outcome='Atoms', source='T7.1, B3, B9',
         text='Smectite is a 2:1 layer clay with a wide space between its layers (1.0-2.0, against 0.72 for kaolinite), so water moves in and out. It swells when wet and shrinks when dry, which bakes the surface hard and opens wide, firm cracks. That gives pace and bounce.'),
    dict(id='cec_high', when=('smectite', '>=', 60), outcome='Atoms', source='T7.1, T4.7',
         text='Smectite carries a large negative charge (-80 to -150 cmol/kg, against -1 to -5 for kaolinite), so it holds water and exchangeable cations (high CEC). Which cation sits on its surface decides how the pitch behaves.'),
    dict(id='smectite_low', when=('smectite', '<=', 30), outcome='Atoms', source='T7.1, B3, CD',
         text='Kaolinite and illite clays barely swell and carry little charge (kaolinite -1 to -5 cmol/kg), so they hold little water and little binding glue. Such a pitch does not crack so much as crumble and powder, which helps spin later in the match.'),
    dict(id='sodic', when=('esp', '>=', 6), outcome='Atoms', source='T4.7, T1.1, B9',
         text='High exchangeable sodium (ESP above the book\'s 3-5 limit) disperses the clay particles: very dense and hard when dry, sticky when wet, and the grass regrows poorly afterwards. This is the Perth mechanism: top pace, weak recovery.'),
    dict(id='calcium', when=('ca_mg', '>=', 2), outcome='Atoms', source='T4.7',
         text='Calcium links clay and humus together, keeping the particles clumped into stable aggregates. The surface holds together and the grass regrows well.'),
    dict(id='silt_high', when=('silt', '>=', 35), outcome='Atoms', source='B3, B9',
         text='High silt weakens cohesion, so the surface powders and crumbles as it dries and the ball loses bounce and carry (the South African pattern).'),
    dict(id='organic_high', when=('organic', '>=', 5), outcome='Life', source='T1.1, B3',
         text='Organic matter above about 5% makes the pitch lose density and soften, and dead plant matter slowly dilutes the clay over the pitch\'s life.'),
    dict(id='compaction_high', when=('compaction', '>=', 7), outcome='Atoms', source='ML paper, B9',
         text='A compacted surface increases ball speed and bounce, letting batters play with greater power and precision. Slow rolling compacts a pitch much more than fast rolling.'),
    dict(id='compaction_low', when=('compaction', '<=', 4), outcome='Atoms', source='ML paper',
         text='A softer, less compacted surface slows the ball and makes it lose speed, which makes shot-making more difficult.'),
    dict(id='visible_cracks', when=('pre_cracks', '>=', 4), outcome='Atoms', source='B3, ICC template, USER',
         text='Visible cracks show the clay has already shrunk as it dried. They tend to widen as the match goes on, adding uneven bounce and, as their edges crumble, help for spin. Grass roots bind the surface, so a grassy pitch can still crack without being dry overall.'),
    dict(id='grass_high', when=('grass_cover', '>=', 6), outcome='Cells', source='Fig 7.4, CD, B3',
         text='Grass roots and fungal threads bind soil particles into aggregates, so the surface crumbles less and lasts longer. Fresh green cover with early moisture also lets the ball seam on day 1.'),
    dict(id='grass_low', when=('grass_cover', '<=', 2), outcome='Cells', source='CD',
         text='With the grass shaved off, nothing binds the surface: baked clay cracks and powders, which gives spinners grip.'),
    dict(id='heat', when=('evaporation', '>=', 7), outcome='Climate', source='B9, CD',
         text='Heat and high evapotranspiration dry the pitch quickly: it hardens for pace early and the day 4-5 breakup comes sooner.'),
    dict(id='cool', when=('evaporation', '<=', 3), outcome='Climate', source='B9, CD',
         text='Cool, damp weather dries clay slowly, which is why highly swelling smectite pitches are not feasible in England and New Zealand. Surfaces stay slower with more movement off the grass.'),
]

# ---------------------------------------------------------------------------------------
# 4. Strategy lines. Every line is paraphrased from the notes; none are invented.
# ---------------------------------------------------------------------------------------
STRATEGY = {
    'heat': ('Bright, baking heat hardens the surface and speeds the day 4-5 breakup. That argues for batting first and banking runs before the pitch deteriorates.', 'CD'),
    'overcast': ('An overcast morning tempts a captain to bowl first and use the new ball while the cloud lasts. Overcast air also helps the ball swing.', 'CD'),
    'green': ('Green top: most dangerous in the first hour with the new ball. Batting gets easier as the grass browns and the moisture burns off.', 'CD'),
    'late_spin': ('Dust and cracks from the fourth day aid spin: expect the surface to crumble and turn as the match wears on.', 'B9, ICC template'),
    'wide_cracks': ('Wide cracks bring extra bounce and variable pace, so fast bowlers keep the advantage into day 5 (the Perth pattern).', 'B3, CD'),
    'dew': ('Evening dew wets the ball and outfield: swing and spin both die, the ball skids on, and batting gets easier. Chasing sides gain in day-night white-ball games.', 'CD, B9'),
    'humid': ('High humidity and monsoon patterns can leave surfaces tacky early in the day.', 'B9'),
    'evening_split': ('"Evening" is a broad window. If play starts early in the evening the sun may still be out, so the side batting first faces warmer, drier conditions with less dew and possibly less swing, while the side batting second faces the later, cooler conditions when dew can arrive.', 'USER, CD'),
}

# ---------------------------------------------------------------------------------------
# 5. Named grounds. Ranges narrow the soil inputs when a ground is mentioned.
#    basis = 'measured'  : numbers from a research table, with a narrow band around them
#                          (about plus or minus 2 points; the band is an assumption)
#            'estimated' : no measured numbers in the research; ranges are estimated from the
#                          research's written description of the pitch (assumption)
#            'region'    : no soil figures for the ground; the regional ranges are used
# ---------------------------------------------------------------------------------------
BASIS_TEXT = {
    'measured': 'laboratory measurements from the research',
    'measured_old': 'laboratory measurements from the research (1980s data)',
    'estimated': "estimated from the research's description of the pitch",
    'region': 'regional ranges only (no ground-specific figures)',
}

GROUND_PROFILES = {
    'perth': dict(title='Perth (WACA)', names=['perth', 'waca'], region='australia', basis='measured_old',
        ranges={'clay': (80, 84), 'silt': (4, 8), 'sand': (1, 4), 'smectite': (80, 90), 'esp': (8, 10), 'ca_mg': (0.4, 0.6)},
        note='Magnesium- and sodium-dominant smectite clay and the quickest pitch in the world: extra-large, wide, consistent cracks add pace, bounce, and variation, most of all by day 5 (B3, B9, CD).'),
    'brisbane': dict(title='Brisbane', names=['brisbane', 'gabba'], region='australia', basis='measured_old',
        ranges={'clay': (66, 70), 'silt': (14, 18), 'sand': (13, 17), 'smectite': (80, 90), 'esp': (0.5, 1), 'ca_mg': (1.8, 2.2)},
        note='Calcium- and magnesium-dominant smectite with balanced silt and sand: large, wide polygonal cracks generate pace, bounce, and desirable variation (B9).'),
    'mcg': dict(title='Melbourne (MCG)', names=['mcg', 'melbourne'], region='australia', basis='measured_old',
        ranges={'clay': (48, 52), 'silt': (14, 18), 'sand': (22, 26), 'smectite': (65, 80), 'esp': (4.3, 5.3), 'ca_mg': (1.4, 1.8)},
        note='Generally assists seam bowlers early, with a springy "tennis-ball" bounce that loses pace. A drop-in pitch, which tends to play truer and a touch tamer (B9, CD).'),
    'scg': dict(title='Sydney (SCG)', names=['scg', 'sydney'], region='australia', basis='measured_old',
        ranges={'clay': (46, 50), 'silt': (13, 17), 'sand': (10, 14), 'smectite': (50, 65), 'esp': (3.5, 4.5), 'ca_mg': (4.5, 5)},
        note='Hardly any cracks because of the large share of non-swelling clay; the surface crumbles and assists spinners later in the match (B9).'),
    'adelaide': dict(title='Adelaide Oval', names=['adelaide'], region='australia', basis='measured_old',
        ranges={'clay': (45, 49), 'silt': (9, 13), 'sand': (26, 30), 'smectite': (40, 50), 'esp': (2.1, 3.1), 'ca_mg': (4.4, 5)},
        note='Batting-friendly early, then a spin-friendly surface as dust builds, helped by calcium smectites and a high share of fine sand. A drop-in pitch (B9, CD, USER).'),
    'wamberal': dict(title='Wamberal-type (Sydney area) soil', names=['wamberal'], region='australia', basis='measured_old',
        ranges={'clay': (53, 57), 'silt': (19, 23), 'sand': (13, 17), 'smectite': (20, 30), 'esp': (3.2, 4.2), 'ca_mg': (3.3, 4.0)},
        note='Hard, then powdery when dry because of high quartz and silt; the dust gives spinners grip (B9).'),
    # Indian grounds below use Tables 9.13-9.16. Mineral figures there are shares of the total clay.
    # ESP is not given in those tables, so it is an upper-bound estimate from the exchangeable cations (assumption).
    'eden_gardens': dict(title='Eden Gardens (Kolkata)', names=['eden gardens', 'kolkata'], region='india', basis='measured',
        ranges={'clay': (57, 61), 'silt': (39, 43), 'sand': (0, 2), 'smectite': (39, 43), 'esp': (2, 6.5), 'ca_mg': (2.6, 3.0)},
        note='Silty clay (59% clay, 41% silt, no sand) with a mixed clay: about 41% smectite, 28% illite, and 31% kaolinite, calcium-dominant. Medium pace and bounce with a medium level of cracks; the cracks crumble in the later stages, favoring spinners (B9, T9.13).'),
    'cuttack': dict(title='Cuttack (Barabati Stadium)', names=['cuttack', 'barabati'], region='india', basis='measured',
        ranges={'clay': (60, 64), 'silt': (35, 39), 'sand': (0, 3), 'smectite': (87, 90), 'esp': (2, 6.2), 'ca_mg': (4.9, 5)},
        note='Silty clay (62% clay, 37% silt) dominated by smectite (about 89%) and rich in calcium. Medium to extra-large, wide cracks generate extra pace, bounce, and variation: an exception to the usual Indian pattern (B9, T9.14).'),
    'ranchi': dict(title='Ranchi (Jharkhand)', names=['ranchi', 'jharkhand'], region='india', basis='measured',
        ranges={'clay': (57, 61), 'silt': (32, 36), 'sand': (5, 9), 'smectite': (43, 46), 'esp': (1, 5), 'ca_mg': (3, 5)},
        note='Silty clay (59% clay, 34% silt, 7% sand) with about 45% smectite, 31% illite, and 21% kaolinite and a very low free swell index. Medium pace and bounce; cracks and their edges crumble later because of the high silt, favoring spinners (B9, T9.15).'),
    'wankhede': dict(title='Wankhede (Mumbai)', names=['wankhede', 'mumbai'], region='india', basis='measured',
        ranges={'clay': (26, 30), 'silt': (50, 54), 'sand': (18, 22), 'smectite': (15, 20)},
        note='Silty clay loam (28% clay, 52% silt, 20% sand) in which kaolinite and quartz are prominent and smectite is nominal; no surface cracks. Pace and bounce early from high dry density, then it crumbles and favors spinners (B9, T9.16).'),
    'wanderers': dict(title='Johannesburg (Wanderers)', names=['wanderers', 'johannesburg'], region='south africa', basis='region', ranges={},
        note='More than 1.5 km above sea level, so the thinner air lets the ball carry faster and further, aiding pace; it swings less (B9, CD).'),
    'dharamshala': dict(title='Dharamshala', names=['dharamshala', 'dharamsala'], region='india', basis='region', ranges={},
        note='At altitude the thinner air lets the ball carry further and faster, giving extra bounce, but it swings less (CD).'),
    'eden_park': dict(title='Eden Park (Auckland)', names=['eden park'], region='new zealand', basis='region', ranges={},
        note='A drop-in pitch grown off-site in a tray: it tends to play truer and a touch tamer, generally good for batting (CD).'),
}

# ---------------------------------------------------------------------------------------
# 6. Match formats and level of play
# ---------------------------------------------------------------------------------------
FORMATS = {
    'limited': ['odi', 't20', 'twenty20', 'one-day', 'one day', 'limited overs', 'limited-overs', 'white-ball', 'white ball', 'ipl', 'bbl', 'psl', 'cpl', 'sa20', 'the hundred', 't10'],
    'test': ['test', 'test match', 'five-day', '5-day', 'red ball', 'red-ball'],
}
FORMAT_NOTES = {
    'limited': 'Limited-overs matches favor batting and are best compared with day 2 or 3 of a Test, when the pitch has dried a little (ideally watering is withheld a day or two longer). Days 2 and 3 are shown (ICC template, CD).',
}
LEVEL_WORDS = ['club', 'school', 'schools', 'amateur', 'junior', 'youth', 'grassroots', 'village', 'college', 'university', 'recreational', 'local']
LEVEL_NOTE = 'Note: this tool is built from research on international-level pitches. At club, school, or amateur level, preparation and surface quality can differ, so treat these estimates as less reliable.'

# ---------------------------------------------------------------------------------------
# 7. Everyday words. A word like "high" is turned into a RANGE of values, so a vague
#    description gives a wider prediction than an exact number does.
#    Index inputs (grass cover, compaction, moisture) follow the scale you chose:
#    low 1-3, moderate 4-6, high 7-8, extreme 9-10 ("garden").
#    Percentage inputs use cut-offs anchored on Table 1.1 (desirable ranges) and Table 9.5
#    (ground comparisons); the exact cut-offs are an assumption.
# ---------------------------------------------------------------------------------------
LEVELS = {
    'none':     ['none', 'minimal', 'bare', 'shaved', 'barren', 'absent', 'no', 'hardly', 'barely', 'scarcely', 'without'],
    'low':      ['low', 'little', 'sparse', 'light', 'thin', 'short', 'small', 'limited', 'hairline', 'tiny', 'superficial', 'faint', 'minor'],
    'moderate': ['moderate', 'medium', 'average', 'some', 'mixed', 'normal', 'moderately'],
    'high':     ['high', 'decent', 'good', 'thick', 'plenty', 'lots', 'lot', 'heavy', 'strong', 'large', 'wide', 'deep', 'big', 'gaping'],
    'extreme':  ['extreme', 'extremely', 'garden', 'lush', 'dense', 'huge', 'massive', 'enormous'],
}
LEVEL_RANGES = {
    'grass_cover':    {'none': (0, 1), 'low': (1, 3), 'moderate': (4, 6), 'high': (7, 8), 'extreme': (9, 10)},
    'compaction':     {'none': (3, 3.5), 'low': (3, 4), 'moderate': (4, 6), 'high': (7, 8), 'extreme': (9, 10)},
    'start_moisture': {'none': (3, 3.5), 'low': (3, 4), 'moderate': (4, 6), 'high': (7, 8), 'extreme': (8.5, 9)},
    'clay':     {'none': (10, 25), 'low': (15, 40), 'moderate': (40, 50), 'high': (50, 70), 'extreme': (70, 85)},
    'silt':     {'none': (5, 8), 'low': (5, 15), 'moderate': (15, 30), 'high': (30, 45), 'extreme': (45, 80)},
    'sand':     {'none': (0, 2), 'low': (0, 10), 'moderate': (10, 20), 'high': (20, 30), 'extreme': (30, 42)},
    'smectite': {'none': (15, 20), 'low': (15, 30), 'moderate': (30, 60), 'high': (60, 80), 'extreme': (80, 90)},
    'esp':      {'none': (0.5, 1), 'low': (0.5, 3), 'moderate': (3, 5), 'high': (5, 8), 'extreme': (8, 11)},
    'organic':  {'none': (0, 0.5), 'low': (0, 2), 'moderate': (2, 5), 'high': (5, 7), 'extreme': (7, 9)},
    'pre_cracks': {'none': (0, 0.5), 'low': (1, 3), 'moderate': (4, 6), 'high': (7, 8), 'extreme': (9, 10)},
}
NOUNS = {
    'grass_cover': ['grass', 'cover', 'roots', 'root'],
    'compaction': ['compaction'],
    'start_moisture': ['moisture'],
    'clay': ['clay'], 'silt': ['silt'], 'sand': ['sand'],
    'smectite': ['smectite', 'montmorillonite'],
    'esp': ['esp', 'sodium'],
    'organic': ['organic'],
    'pre_cracks': ['crack', 'cracks', 'cracked', 'cracking'],
}
# everyday soil words that imply several inputs at once
PHRASES = {
    'black soil':   ({'smectite': 'high', 'clay': 'high'}, 'Black soil is smectite-rich, fine and water-holding (CD)'),
    'soil is black': ({'smectite': 'high', 'clay': 'high'}, 'Black soil is smectite-rich, fine and water-holding (CD)'),
    'soil looks black': ({'smectite': 'high', 'clay': 'high'}, 'Black soil is smectite-rich, fine and water-holding (CD)'),
    'black clay':   ({'smectite': 'high', 'clay': 'high'}, 'Black soil is smectite-rich, fine and water-holding (CD)'),
    'soil is red':  ({'smectite': 'low', 'sand': 'moderate'}, 'Red soil is kaolinite-dominant, coarser and barely swells (CD)'),
    'soil looks red': ({'smectite': 'low', 'sand': 'moderate'}, 'Red soil is kaolinite-dominant, coarser and barely swells (CD)'),
    'red clay':     ({'smectite': 'low', 'sand': 'moderate'}, 'Red soil is kaolinite-dominant, coarser and barely swells (CD)'),
    'reddish soil': ({'smectite': 'low', 'sand': 'moderate'}, 'Red soil is kaolinite-dominant, coarser and barely swells (CD)'),
    'uncracked':    ({'pre_cracks': 'none'}, 'No visible cracks'),
    'crack-free':   ({'pre_cracks': 'none'}, 'No visible cracks'),
    'crack free':   ({'pre_cracks': 'none'}, 'No visible cracks'),
    'black cotton': ({'smectite': 'high', 'clay': 'high'}, 'Black soil is smectite-rich, fine and water-holding (CD)'),
    'red soil':     ({'smectite': 'low', 'sand': 'moderate'}, 'Red soil is kaolinite-dominant, coarser and barely swells (CD)'),
    'sandy':        ({'sand': 'high'}, 'Sandy soil'),
    'silty':        ({'silt': 'high'}, 'Silty soil'),
    'clayey':       ({'clay': 'high'}, 'Clay-rich soil'),
}
# time of day (checked in this order)
TIME_WORDS = {   # checked in this order; "evening" is a broad window (the sun may still be out)
    'evening':   ['evening', 'tonight', 'day-night', 'day/night', 'day night', 'twilight', 'dusk', 'sunset', 'under lights', 'under the lights', 'under floodlights', 'under the floodlights', 'floodlights', 'floodlit'],
    'night':     ['night', 'late night'],
    'afternoon': ['afternoon', 'midday'],
    'morning':   ['morning'],
}


# ---------------------------------------------------------------------------------------
# 8. Cities (so a place name is recognized even without a ground profile) and seasons.
#    A city only sets the country, which brings in that country's ranges and notes.
# ---------------------------------------------------------------------------------------
CITY_REGION = {
    # India
    'delhi': 'india', 'new delhi': 'india', 'chennai': 'india', 'bengaluru': 'india', 'bangalore': 'india',
    'hyderabad': 'india', 'pune': 'india', 'ahmedabad': 'india', 'mohali': 'india', 'chandigarh': 'india',
    'jaipur': 'india', 'lucknow': 'india', 'kanpur': 'india', 'nagpur': 'india', 'indore': 'india',
    'rajkot': 'india', 'visakhapatnam': 'india', 'guwahati': 'india', 'raipur': 'india',
    # Pakistan, Sri Lanka, Bangladesh, UAE
    'karachi': 'pakistan', 'lahore': 'pakistan', 'rawalpindi': 'pakistan', 'multan': 'pakistan', 'peshawar': 'pakistan',
    'colombo': 'sri lanka', 'galle': 'sri lanka', 'kandy': 'sri lanka', 'pallekele': 'sri lanka', 'dambulla': 'sri lanka',
    'dhaka': 'bangladesh', 'mirpur': 'bangladesh', 'chittagong': 'bangladesh', 'chattogram': 'bangladesh', 'sylhet': 'bangladesh',
    'dubai': 'uae', 'abu dhabi': 'uae', 'sharjah': 'uae',
    # England
    'london': 'england', 'manchester': 'england', 'leeds': 'england', 'birmingham': 'england',
    'nottingham': 'england', 'southampton': 'england', 'durham': 'england', 'edgbaston': 'england',
    # Australia
    'hobart': 'australia', 'canberra': 'australia', 'geelong': 'australia',
    # South Africa
    'cape town': 'south africa', 'durban': 'south africa', 'centurion': 'south africa', 'pretoria': 'south africa',
    'gqeberha': 'south africa', 'port elizabeth': 'south africa', 'bloemfontein': 'south africa',
    # New Zealand
    'auckland': 'new zealand', 'wellington': 'new zealand', 'christchurch': 'new zealand', 'hamilton': 'new zealand',
    'dunedin': 'new zealand', 'mount maunganui': 'new zealand', 'napier': 'new zealand',
    # West Indies
    'barbados': 'west indies', 'bridgetown': 'west indies', 'kingston': 'west indies', 'jamaica': 'west indies',
    'trinidad': 'west indies', 'port of spain': 'west indies', 'antigua': 'west indies', 'st lucia': 'west indies',
    'grenada': 'west indies', 'guyana': 'west indies', 'georgetown': 'west indies',
    # well-known grounds: recognized so the country's ranges and notes are used (no ground-specific figures yet)
    "lord's": 'england', 'lords': 'england', 'the oval': 'england', 'kennington': 'england',
    'old trafford': 'england', 'headingley': 'england', 'trent bridge': 'england',
    'chinnaswamy': 'india', 'chepauk': 'india', 'feroz shah kotla': 'india', 'arun jaitley stadium': 'india',
    'narendra modi stadium': 'india', 'gaddafi stadium': 'pakistan', 'sher-e-bangla': 'bangladesh',
    'sheikh zayed stadium': 'uae', 'newlands': 'south africa', 'kingsmead': 'south africa',
    'supersport park': 'south africa', 'basin reserve': 'new zealand', 'hagley oval': 'new zealand',
    'kensington oval': 'west indies', 'sabina park': 'west indies', 'queen\'s park oval': 'west indies',
    # USA
    'new york': 'usa', 'dallas': 'usa', 'houston': 'usa', 'florida': 'usa', 'lauderhill': 'usa', 'los angeles': 'usa',
}

MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
          'september', 'october', 'november', 'december']
SEASON_WORDS = {
    'monsoon': ['monsoon', 'rainy season', 'wet season'],
    'summer': ['summer'], 'winter': ['winter'], 'spring': ['spring'], 'autumn': ['autumn'],
}
# how a season changes how fast the pitch dries (shift on the 1-10 climate scale; an assumption)
SEASON_EVAP_SHIFT = {'summer': 1, 'winter': -1, 'monsoon': -2, 'spring': 0, 'autumn': 0}
SOUTHERN_REGIONS = {'australia', 'south africa', 'new zealand'}
MONSOON_REGIONS = {'india', 'bangladesh', 'pakistan', 'sri lanka'}


def season_for(month, region):
    """Turn a month into a season, using the hemisphere and the monsoon belt (assumption)."""
    m = MONTHS.index(month) + 1
    if region in MONSOON_REGIONS:
        if m in (6, 7, 8, 9):
            return 'monsoon'
        return {3: 'summer', 4: 'summer', 5: 'summer', 10: 'autumn', 11: 'autumn'}.get(m, 'winter')
    if region in SOUTHERN_REGIONS:
        m = (m + 5) % 12 + 1          # shift six months
    return {12: 'winter', 1: 'winter', 2: 'winter', 3: 'spring', 4: 'spring', 5: 'spring',
            6: 'summer', 7: 'summer', 8: 'summer', 9: 'autumn', 10: 'autumn', 11: 'autumn'}[m]


REGION_SEASON_NOTES = {
    ('pakistan', 'winter'): 'In winter Pakistani pitches are flat, a batting paradise (B9, CD).',
    ('pakistan', 'summer'): 'In summer Pakistani pitches help spinners (B9, CD).',
}

# ---------------------------------------------------------------------------------------
# 9. Playbook: toss and batting. Every line is paraphrased from the notes; none are invented.
#    Format: key -> (text, source).
#
#    PENDING (conflicts in the notes, waiting for your ruling, so NOT encoded yet):
#      - England: "batting first is the better bet" vs "teams are eager to bowl first on a green morning"
#      - India: the sentence calling something "the worst bet" is ambiguous (batting or bowling first?)
#      - Evenings: "harder to bat as the light fades (swing and grip)" vs "dew makes batting easier"
# ---------------------------------------------------------------------------------------
PLAYBOOK = {
    # --- toss: points toward batting first
    'toss_heat': ('Bright, baking heat dries and hardens the surface and speeds up the breakup on days 4 and 5. That argues for batting first and banking runs before the pitch deteriorates, and captains are reluctant to send their bowlers out to toil in fierce sun.', 'CD'),
    'toss_worn': ('On a pitch that wears and turns late, batting last on the worn surface is misery, which is why the side batting first fights hard for a big first-innings lead.', 'CD'),
    'toss_india': ('In India the surface only deteriorates, so batting last on a turning track is a nightmare. Batting first and posting a big total is gold, and bowling first is at your peril.', 'CD'),
    # --- toss: points toward bowling first
    'toss_overcast': ('An overcast morning tempts a captain to bowl first and use the new ball while the clouds last. The idea that cloud helps the ball swing is still a theory rather than a settled fact.', 'CD'),
    'toss_green': ('With a green tinge on the first morning, teams are eager to bowl first: fresh, moist grass lets the ball grip and dart sideways off the pitch.', 'CD'),
    'toss_dew': ('In day-night white-ball matches, and especially where play runs late or under lights, heavy evening dew makes the ball skid onto the bat and neutralizes spin, giving chasing teams an edge. Chasing means bowling first.', 'CD, B9'),
    'toss_england_bat': ('In England batting first is still described as the better bet, because the pitch is at its most bowler-friendly early and then flattens out.', 'CD'),
    'toss_bowl_lean': ('Fielding first and capitalizing on the bowling-friendly conditions is probably the best bet.', 'USER'),
    'toss_bat_confident': ('A team that is very confident it can see out the first hour of fresh grass and moisture can bat first.', 'USER'),
    'toss_dry_worsening': ('A dry surface that will only get worse favors batting first, as historic Test surfaces in India have.', 'USER, CD'),
    'toss_flat': ('On an extremely flat pitch the surface itself gives little reason to prefer either choice, so the call depends on the time of day, the weather, and the team.', 'USER'),
    'toss_limited_pitch': ('In limited-overs matches batting in the evening becomes much easier because dew neutralizes spin and seam, but whether that decides the toss depends on the pitch itself.', 'USER, CD'),
    'toss_india_flat': ('If the pitch turns out to be extremely flat, as many recent Indian pitches have been, the call depends on the time of day, the weather, and the team.', 'USER'),
    'toss_general': ('As a general rule, the coin matters less than people think and bowling first is underrated, but the right call is always specific to the conditions in front of you.', 'CD'),
    # --- batting
    'bat_green': ('On a green top the first hour with the new ball is the most dangerous. The bounce is honest, and as the grass browns and the moisture burns off through the first day, batting gets easier.', 'CD'),
    'bat_quick': ('On a quick, bouncy surface the fast bowlers will fancy their chances, and batters need to be ready for the short ball.', 'CD'),
    'bat_australia': ('Australian pitches give hard, fast, true bounce, with the ball climbing chest-high off a length, which rewards batters who rock back.', 'CD'),
    'bat_tennis': ('A spongy, tennis-ball bounce makes hitting on the up risky.', 'B9'),
    'bat_true': ('A hard, well-bound clay surface gives honest, predictable bounce, so the batter can trust it and play his shots. Black soil rewards drives and pulls.', 'CD'),
    'bat_slow': ('On a surface with less clay the ball sits down low and slow, timing is a struggle, and an edge can die before it reaches the slips.', 'CD'),
    'bat_days23': ('Days 2 and 3 are the ideal batting days: the pitch has dried, is bouncier and quicker, and the ball comes nicely onto the bat.', 'ICC template'),
    'bat_late': ('From day 4 the surface starts to crumble and the cracks open, which slows the pitch, makes the bounce inconsistent, and brings spin into play. This is accentuated on day 5.', 'ICC template'),
    'bat_red': ('Red soil gives good, fair bounce early but powders and turns sharply as the match wears on. Its wide variation in behavior tests the batter\'s endurance.', 'CD, B9'),
    'bat_cracks': ('Balls that land on a crack, just behind one, or where cracks cross behave differently, so watch where the ball is pitching.', 'B9'),
    'bat_dew': ('Once the dew settles, the ball skids on, the outfield quickens, and batting suddenly gets easier, because swing and spin both die.', 'CD'),
    'bat_altitude': ('At altitude the thinner air lets the ball carry further and faster, giving extra bounce and value to attacking strokes, but the ball swings less.', 'CD'),
    'bat_leave': ('On a seaming pitch, leave the ball and do not chase it.', 'USER'),
    'bat_damp_film': ('The most feared combination is a hard surface with a thin, damp film on top, which seams extremely during the morning session.', 'CD'),
    'bat_footwork': ('On a turning pitch, use the depth of the crease and your footwork.', 'USER'),
    'bat_rough': ('As the surface dries, rough spots from wear and tear (footmarks and cracks) appear.', 'B9'),
    'bat_cash_in': ('On a track that is good early and then deteriorates, cash in early. The same applies to any period when the surface is flat for a limited time, such as days 2 and 3 of a Test or once the dew settles.', 'USER, ICC template, CD'),
    'bat_cash_in_limited': ('Cash in while the surface is flat for a limited time, such as once the dew settles.', 'USER, CD'),
    'bat_light': ('As the light is lost, early-evening moisture can bring extra swing and grip, so batting can be harder before the dew settles.', 'B9'),
    'bat_reverse': ('A dry, abrasive outfield scuffs the ball quickly and brings reverse swing sooner, so expect it later in the innings.', 'CD'),
    'bat_nz': ('Early on, New Zealand pitches are hard, bouncy, and fast, so it is best for batters to take time to adjust to the conditions. In open stadiums wind can speed the ball up at one end and slow it down at the other, and adjusting to that is often the most trying part for visiting teams.', 'B9'),
    'bat_england_spring': ('Early in the season English pitches can be unpredictable.', 'B9'),
    'bat_england_summer': ('In an English summer the pitches crack and lose their green, becoming harder and making batting easier.', 'B9'),
}

# Things a captain can check at the pitch, from the notes (shown for inputs the user has not given).
INSPECTION_CUES = {
    'grass_cover': ('Grass: how much, what color, how even. A hard pitch under thick green cover helps the seamers, drier browner grass offers less, and a living, even mat with strong roots binds the soil so it crumbles less. Bald patches warn that the surface may fall apart sooner, and alternating darker and lighter stripes mean the bounce will vary.', 'CD'),
    'pre_cracks': ('Cracks: every pitch cracks as it dries, but how matters most. Press a thumb into them: small cracks that shift mean a soft, slow pitch, while wide, plate-like cracks that stay firm mean pace and bounce. If the soil crumbles under a light touch, the pitch will break up and take spin as the match goes on.', 'CD, B9'),
    'compaction': ('Hardness: tap the surface with a bat. A clean ring means hard and fast, and a dull, hollow thud means soft and slow.', 'CD'),
    'start_moisture': ('Moisture: drag a boot stud or fingernail across the surface. Clean, dusty holes mean it is dry, and a slight sticky tug means there is moisture. A dark surface with a low sheen is well watered and true, while an ash-gray, dull one has been baked dry and will likely crack and turn.', 'CD'),
}


# ---------------------------------------------------------------------------------------
# 10. Team balance, ball types, regional notes and rolling
# ---------------------------------------------------------------------------------------
TEAM_BALANCE = {
    'spin': ('On a turning pitch, play more spin.', 'USER'),
    'pace': ('On a pace-aiding pitch, play more pace. Whether seam or swing helps most varies with the conditions.', 'USER'),
    'both': ('A result pitch gives the seamers something early and the spinners plenty late.', 'CD'),
    'seam': ('Seam movement comes from grass and early-morning moisture.', 'CD'),
    'swing': ('Swing is commonly said to be helped by overcast, humid air, and in New Zealand by the nearby sea, though the effect of cloud and humidity is unproven.', 'CD, B9'),
    'reverse': ('A dry, abrasive outfield brings reverse swing sooner, while a lush green one keeps the ball newer so the quicks get conventional movement deeper into the innings.', 'CD'),
}
REGION_EXTRA = {
    'england': [('England uses the Dukes ball, which swings and seams for hours because of its prominent seam.', 'CD')],
    'west indies': [('The West Indies use the Dukes ball, which swings and seams for hours because of its prominent seam.', 'CD')],
    'india': [
        ('India uses the SG ball, which has the most pronounced seam, staying proud and scuffing up on dry surfaces to feed spin and reverse swing.', 'CD'),
        ('Recent Indian pitches have often been extremely flat, so judge the surface in front of you rather than assuming it will deteriorate.', 'USER'),
        ('Newer venues, including the green tops at Mohali and Dharamshala, have given Indian cricket a greater variety of pitches.', 'B9'),
    ],
}
ROLLER_LINES = {
    'cracks': ('On a pitch with heavy cracks, a heavy roller settles the cracks evenly and makes batting slightly more comfortable.', 'B9'),
    'wear': ('A heavy roller used later in a match accentuates the cracks, wear and tear, and can powder the pitch, which assists the bowlers, especially the spinners.', 'B9'),
    'slow': ('Slow rolling compacts a pitch much more than fast rolling.', 'B9'),
}

# Rolling is turned into a compaction level. Heavier rollers and slower rolling compact more [B9];
# the exact levels are an assumption. Timing of the rolling is noted but not modeled.
LEVEL_ORDER = ['low', 'moderate', 'high', 'extreme']
ROLL_WORDS = {      # checked in this order
    'over':  ['over-rolled', 'overrolled', 'over rolled', 'overrolling'],
    'none':  ['not rolled', 'unrolled', 'no rolling', 'not been rolled', 'has not been rolled', "hasn't been rolled", 'without rolling'],
    'heavy': ['heavy roller', 'heavy rolling', 'heavily rolled', 'rolled heavily'],
    'light': ['light roller', 'light rolling', 'lightly rolled', 'rolled lightly'],
}
ROLL_BASE = {'none': 'low', 'light': 'moderate', 'rolled': 'moderate', 'heavy': 'high', 'over': 'extreme'}
ROLL_SPEED = {
    'slow': ['slow rolling', 'slowly rolled', 'rolled slowly', 'slow roller', 'rolled slow'],
    'fast': ['fast rolling', 'rolled quickly', 'quickly rolled', 'rolled fast', 'quick rolling'],
}
ROLL_WHEN = ['this morning', 'this afternoon', 'last night', 'yesterday', 'today', 'overnight', 'before play',
             'before the match', 'between innings', 'the day before', 'two days ago']