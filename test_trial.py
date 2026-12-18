from parser import parse
from predict import predict_range

results = []


def check(name, ok):
    ok = bool(ok)
    results.append(ok)
    print('PASS' if ok else 'FAIL', '-', name)


# 1. the parser reads a typical sentence
p = parse('grassy pitch in England, overcast, clay 40, smectite 30')
check('parser finds the type word, region, weather and soil numbers',
      p['types'] == ['grassy'] and p['regions'] == ['england'] and 'overcast' in p['weather']
      and p['known'] == {'clay': 40.0, 'smectite': 30.0})

# 2. "grass cover 1" must not be read as the word "grassy"
p = parse('grass cover 1, clay 50')
check('"grass cover 1" is read as a number, not as a grassy pitch',
      p['types'] == [] and p['known'].get('grass_cover') == 1.0)

# 3. the research says Perth-type soil is faster than English soil
perth = predict_range({'clay': 82, 'silt': 6, 'sand': 2, 'smectite': 85, 'esp': 8.9, 'ca_mg': 0.5},
                      region='australia')
eng = predict_range({'clay': 47, 'silt': 24, 'sand': 29, 'smectite': 47}, region='england')
check('Perth-type soil is faster than English soil (day 3 pace)',
      perth['days'][3]['pace'][1] > eng['days'][3]['pace'][1])
check('Perth-type soil has wider cracks than English soil by day 5',
      perth['days'][5]['cracking'][1] > eng['days'][5]['cracking'][1])

# 4. a crumbly (kaolinite-type) pitch turns more late than early
crumbly = predict_range({'clay': 45, 'silt': 40, 'sand': 10, 'smectite': 15})
check('a crumbly pitch helps spin more on day 5 than on day 1',
      crumbly['days'][5]['spin'][1] > crumbly['days'][1]['spin'][1])

# 5. more information gives a narrower range
wide = predict_range({})
narrow = predict_range({'clay': 60, 'silt': 15, 'sand': 15, 'smectite': 70, 'esp': 3, 'ca_mg': 3})
w, n = wide['days'][3]['pace'], narrow['days'][3]['pace']
check('more information gives a narrower pace range', (n[2] - n[0]) < (w[2] - w[0]))

# 6. weather: a hot day dries the pitch faster than a damp one
hot = predict_range({'clay': 60, 'silt': 15, 'sand': 15, 'smectite': 70}, weather=['hot'])
damp = predict_range({'clay': 60, 'silt': 15, 'sand': 15, 'smectite': 70}, weather=['damp'])
check('heat brings wide cracks forward compared with damp weather (day 4)',
      hot['days'][4]['cracking'][1] > damp['days'][4]['cracking'][1])

# 7. grounds, formats and level of play
p = parse('Eden Gardens Kolkata evening T20 club cricket')
check('parser finds the ground, format, weather and level of play',
      p['grounds'] == ['eden_gardens'] and p['formats'] == ['limited'] and p['time'] == 'evening'
      and 'club' in p['level'])

perth_g = predict_range(ground='perth', region='australia')
wank = predict_range(ground='wankhede', region='india')
check('a named ground narrows the soil ranges (Perth pace range is narrower than with no ground)',
      (perth_g['days'][3]['pace'][2] - perth_g['days'][3]['pace'][0]) <
      (predict_range()['days'][3]['pace'][2] - predict_range()['days'][3]['pace'][0]))
check('Perth is faster than Wankhede on day 3 and Wankhede turns more by day 5',
      perth_g['days'][3]['pace'][1] > wank['days'][3]['pace'][1]
      and wank['days'][5]['spin'][1] > perth_g['days'][5]['spin'][1])

# 8. limited overs drop the day 4-5 advice
from explain import strategy_lines
test_lines = strategy_lines(wank, [], fmt=None)
t20_lines = strategy_lines(wank, [], fmt='limited')
check('limited-overs advice leaves out the day 4-5 breakup line',
      any('fourth day' in l for l in test_lines) and not any('fourth day' in l for l in t20_lines))

# 9. everyday words, scale ranges, phrases and time of day
p = parse('high grass cover, black soil, Eden Gardens')
check('"high grass cover" reads as 7-8 and "black soil" as high smectite and clay',
      p['ranges'].get('grass_cover') == (7, 8) and p['ranges'].get('smectite') == (60, 80)
      and p['ranges'].get('clay') == (50, 70))
check('"very minimal grass" reads as the bottom of the scale',
      parse('very minimal grass')['ranges'].get('grass_cover') == (0, 1))
p = parse('grass cover 8, low clay')
check('a typed number wins and a described input still works',
      p['known'].get('grass_cover') == 8.0 and p['ranges'].get('clay') == (15, 40))

thick = predict_range(known_ranges={'grass_cover': (9, 10)})
bare = predict_range(known_ranges={'grass_cover': (0, 1)})
check('thick grass gives more day-1 seam than a bare pitch',
      thick['days'][1]['seam'][1] > bare['days'][1]['seam'][1])
check('a bare pitch crumbles more by day 5 than a thick-grass pitch',
      bare['days'][5]['crumbling'][1] > thick['days'][5]['crumbling'][1])

r = predict_range()
check('overcast advice needs a morning or unknown time, and dew advice needs evening',
      any('overcast' in l.lower() for l in strategy_lines(r, ['overcast'], time_of_day='morning'))
      and not any('overcast' in l.lower() for l in strategy_lines(r, ['overcast'], time_of_day='evening'))
      and any('dew' in l.lower() for l in strategy_lines(r, [], time_of_day='evening')))

# 10. cities, leagues, seasons, evening vs night
p = parse('IPL match in Ahmedabad')
check('a city sets the country and a league name sets the format',
      p['regions'] == ['india'] and p['formats'] == ['limited'] and p['places'] == ['ahmedabad'])
from knowledge import season_for
check('months turn into seasons by hemisphere and monsoon belt',
      season_for('december', 'australia') == 'summer' and season_for('july', 'india') == 'monsoon'
      and season_for('january', 'england') == 'winter')
wet = predict_range({'clay': 60, 'silt': 15, 'sand': 15, 'smectite': 70}, season='monsoon')
dry = predict_range({'clay': 60, 'silt': 15, 'sand': 15, 'smectite': 70}, season='summer')
check('a monsoon pitch dries slower than a summer pitch (day 4 cracks)',
      dry['days'][4]['cracking'][1] > wet['days'][4]['cracking'][1])
r = predict_range()
ev = strategy_lines(r, [], fmt='limited', time_of_day='evening')
nt = strategy_lines(r, [], fmt='limited', time_of_day='night')
check('"evening" explains the first-vs-second innings difference; "night" does not',
      any('broad window' in l for l in ev) and not any('broad window' in l for l in nt)
      and any('dew' in l.lower() for l in nt))

# 11. famous grounds are recognized as places in their country
p = parse("Test at Lord's, overcast")
check("Lord's is recognized as a place in England", p['regions'] == ['england'] and p['places'] == ["lord's"])

# 12. visible cracks
p = parse('The pitch has cracks running across it, but it also has a lot of grass on it.')
check('"cracks" with no size is read as moderate, and "a lot of grass" as high grass cover',
      p['ranges'].get('pre_cracks') == (4, 6) and p['ranges'].get('grass_cover') == (7, 8) and p['notes'])
check('"wide cracks" is read as high and "no cracks" as none',
      parse('it has wide cracks')['ranges'].get('pre_cracks') == (7, 8)
      and parse('there are no cracks')['ranges'].get('pre_cracks') == (0, 0.5))
cracked = predict_range(known_ranges={'pre_cracks': (7, 8)})
clean = predict_range(known_ranges={'pre_cracks': (0, 0.5)})
check('a pitch that already has wide cracks shows them on day 1, a clean one does not',
      cracked['days'][1]['cracking'][1] > 6 and clean['days'][1]['cracking'][1] < 2)
grass_c = predict_range(known_ranges={'pre_cracks': (7, 8), 'grass_cover': (7, 8)})
bare_c = predict_range(known_ranges={'pre_cracks': (7, 8), 'grass_cover': (0, 1)})
check('cracks and thick grass can coexist: cracks stay high, but the grass binds the surface (less crumbling)',
      grass_c['days'][3]['cracking'][1] > 6 and grass_c['days'][5]['crumbling'][1] < bare_c['days'][5]['crumbling'][1])

# 13. full-sentence reading
p = parse('The lab report gives 60 percent clay, 50 percent silt, 30 percent sand and 5 percent smectite.')
check('"30 percent sand and 5 percent smectite" gives sand 30 and smectite 5 (the 5 is then out of range)',
      p['known'].get('sand') == 30.0 and p['known'].get('clay') == 60.0 and p['known'].get('silt') == 50.0
      and ('smectite', 5.0) in p['ignored'])
p = parse('clay 55 percent silt 20 sand 15')
check('"clay 55 percent silt 20" still pairs each number with the word before it',
      p['known'] == {'clay': 55.0, 'silt': 20.0, 'sand': 15.0})
check('"tonight" and "under the lights" both mean evening',
      parse("we play tonight")['time'] == 'evening' and parse('a match under the lights')['time'] == 'evening')

# 14. toss and batting playbook
from playbook import toss_advice, batting_advice, inspection_cues
hot = predict_range({'clay': 60, 'silt': 15, 'sand': 15, 'smectite': 70}, weather=['hot'])
bat, bowl, _neutral, _general = toss_advice(hot, ['hot'], fmt=None)
check('heat in a Test points toward batting first',
      any('banking runs' in x[0] for x in bat))
oc = predict_range(weather=['overcast'])
check('an overcast morning points toward bowling first, but an overcast evening does not',
      any('overcast morning' in x[0] for x in toss_advice(oc, ['overcast'], 'morning', None)[1])
      and not any('overcast morning' in x[0] for x in toss_advice(oc, ['overcast'], 'evening', None)[1]))
ev = predict_range(weather=['dew'])
check('dew in a limited-overs match points toward bowling first (chasing)',
      any('chasing' in x[0].lower() for x in toss_advice(ev, ['dew'], 'evening', 'limited')[1]))
check('with no strong signal the toss section says so (no bat or bowl lines)',
      toss_advice(predict_range(), [], None, 'limited')[0] == [] and toss_advice(predict_range(), [], None, 'limited')[1] == [])
gr = predict_range(known_ranges={'grass_cover': (9, 10), 'start_moisture': (7, 8)})
check('a green pitch gets the first-hour new-ball warning',
      any('first hour' in x[0] for x in batting_advice(gr, [])))
mcg = predict_range(ground='mcg')
check('MCG gets the tennis-ball bounce warning',
      any('hitting on the up' in x[0] for x in batting_advice(mcg, [], ground='mcg')))
eng = predict_range(region='england', season='spring')
check('early-season England gets the "unpredictable" note',
      any('unpredictable' in x[0] for x in batting_advice(eng, [], region='england', season='spring')))
cues = inspection_cues(predict_range(known_ranges={'pre_cracks': (4, 6)}))
check('pitch-check cues are only offered for details the user did not give',
      any(x[0].startswith('Grass') for x in cues) and not any(x[0].startswith('Cracks') for x in cues))

# 15. rolling, your toss rulings, evening light, team balance
from playbook import team_balance, region_lines, rolling_lines
check('a slow, heavy roller reads as extreme compaction, "not rolled" as low, and "rolled" alone as moderate',
      parse('The pitch was rolled slowly with a heavy roller')['ranges'].get('compaction') == (9, 10)
      and parse('It has not been rolled')['ranges'].get('compaction') == (3, 4)
      and parse('It was rolled this morning')['ranges'].get('compaction') == (4, 6))
p = parse('Compaction is low but it was rolled with a heavy roller')
check('an explicit compaction word beats the roller, and the rolling time is noted but not modeled',
      p['ranges'].get('compaction') == (3, 4) and any('not modeled' in n for n in parse('rolled this morning')['notes']))

eng_g = predict_range(known_ranges={'grass_cover': (9, 10), 'start_moisture': (7, 8)}, region='england')
b, w, n_, g_ = toss_advice(eng_g, [], 'morning', None, 'england')
check('a green English morning shows both sides: bowling first as the likelier call, batting first if very confident',
      any('best bet' in x[0] for x in w) and any('very confident' in x[0] for x in b)
      and any('better bet' in x[0] for x in b))
ind = predict_range(region='india')
b, w, n_, g_ = toss_advice(ind, [], None, None, 'india', styles=['flat'])
check('an Indian pitch described as flat says the call depends on time, weather, and team (no "nightmare" line)',
      any('extremely flat' in x[0] for x in n_) and not any('nightmare' in x[0] for x in b))
crumbly = predict_range(known_ranges={'smectite': (15, 30), 'grass_cover': (0, 1)}, region='india')
b, w, n_, g_ = toss_advice(crumbly, [], None, None, 'india')
check('a dry, deteriorating Indian Test points toward batting first',
      any('nightmare' in x[0] for x in b))
check('a turning pitch gets the footwork line, "cash in early", and "play more spin"',
      any('footwork' in x[0] for x in batting_advice(crumbly, [], region='india'))
      and any('cash in early' in x[0] for x in batting_advice(crumbly, [], region='india'))
      and any('play more spin' in x[0] for x in team_balance(crumbly, [], region='india')))
check('a seaming pitch gets "leave and do not chase", and "play more pace"',
      any('do not chase' in x[0] for x in batting_advice(gr, []))
      and any('play more pace' in x[0] for x in team_balance(gr, [])))
check('evening batting mentions the light being lost before the dew settles',
      any('before the dew settles' in x[0] for x in batting_advice(predict_range(), [], 'evening', 'limited')))
cr = predict_range(known_ranges={'pre_cracks': (9, 10)})
nc = predict_range(known_ranges={'pre_cracks': (0, 0.5)})
check('a heavy roller settles heavy cracks, but powders an ordinary pitch later in the match',
      any('settles the cracks' in x[0] for x in rolling_lines(cr, {'roller': 'heavy', 'speed': None}))
      and any('powder' in x[0] for x in rolling_lines(nc, {'roller': 'heavy', 'speed': None})))
check('India shows the SG ball and the note about recent flat pitches',
      any('SG ball' in x[0] for x in region_lines('india')) and any('extremely flat' in x[0] for x in region_lines('india')))

check('"rolled last night" is not read as the time of the match',
      parse('It was rolled with a heavy roller last night and it is overcast this morning')['time'] == 'morning'
      and parse('We play tonight and it was rolled last night')['time'] == 'evening')

print('\n%d of %d checks passed' % (sum(results), len(results)))