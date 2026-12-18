"""
pitch_rules.py - the research relationships, written as code.

Every term below comes from a relationship in the research notes (source labels in
brackets). The DIRECTION of each effect comes from the notes. The SIZE of each weight is
a modeling choice (the notes are qualitative), so weights are collected in one place
(W) and were fixed before testing against real grounds, not tuned to fit them.
ONE ADDITION AFTER TESTING: 'firm_nonswelling' was added later, after a review showed the
model gave red/kaolinitic soils low pace on day 1 although the notes say they play with good,
even bounce early (CD, B9 Wankhede). It was not chosen by looking at the ground results.

Source labels:  ICC = ICC ideal 5-day template (Ch.1)   B3 / B9 = book chapters 3 / 9
                T1.1 = Table 1.1   T4.7 = Table 4.7   CD = The Cricket Daily series
                H1 = the notes' own hypothesis (not a sourced fact)

Outputs are RELATIVE INDICES (0-10), not physical units. The notes contain no measured
bounce heights or speeds, so none are claimed.
"""
import numpy as np

# ---- tunable weights (directions from the notes, sizes are assumptions) -------------
W = dict(
    # pace / bounce
    pace_base=3.6,
    smectite_dry=2.6,      # smectite + dry conditions -> pace, bounce [B9, CD]
    clay_amount=0.9,       # more clay -> faster, truer bounce, but type matters more [CD]
    na_mg_dry=1.6,         # Na/Mg dispersion -> very high dry density, hard when dry [T4.7, B9 Perth]
    compaction=1.6,        # compacted, rolled surface -> pace and bounce [ICC, B3]
    silt_pen=1.8,          # high silt -> less bounce and carry [B9 South Africa]
    organic_pen=1.8,       # organic matter above 5% -> soft, loses density [T1.1]
    moist_soft=1.2,        # damp, uncompacted surface absorbs energy [CD, user reasoning]
    wide_crack_bonus=0.7,  # wide firm cracks -> extra pace and bounce [B3, B9 Perth]
    crumble_pen=2.6,       # crumbling slows the pitch and kills bounce [ICC day 4-5]
    firm_nonswelling=2.2,  # firm, dry, non-swelling (kaolinitic/red) soil: good, even bounce early [CD black vs red table, B9 Wankhede]
    # cracks / crumbling
    crack_gain=1.25,
    crack_edge=0.25,       # cracks that are already visible make the edges crumble sooner [B9 Ranchi]
    crumble_gain=1.5,
    # balance hypothesis (H1): a mix of swelling and non-swelling clay is batting-friendly
    balance_bonus=1.0,
)


def _clip(x, lo=0.0, hi=1.0):
    return np.clip(x, lo, hi)


def evaluate(clay, silt, sand, smectite, esp, ca_mg, organic,
             grass_cover, compaction, start_moisture, evaporation, pre_cracks, day):
    """Return a dict of outputs for arrays/scalars of inputs. All indices are 0-10."""
    clay, silt, sand, smectite, esp, ca_mg, organic, grass_cover, compaction, \
        start_moisture, evaporation, pre_cracks, day = [np.asarray(v, dtype=float) for v in (
            clay, silt, sand, smectite, esp, ca_mg, organic, grass_cover, compaction,
            start_moisture, evaporation, pre_cracks, day)]

    # normalized factors (0-1)
    sm = _clip(smectite / 100)
    cl = _clip((clay - 20) / 60)
    si = _clip(silt / 45)
    sa = _clip(sand / 30)
    es = _clip(esp / 11)            # sodium dispersion (T1.1 limit is 3-5)
    ca = _clip(ca_mg / 5)           # calcium dominance -> flocculation, binding [T4.7]
    org_excess = _clip((organic - 5) / 4)   # T1.1: organic matter should stay under 5%
    gr = _clip(grass_cover / 10)
    cp = _clip(compaction / 10)
    ev = _clip(evaporation / 10)
    m0 = _clip(start_moisture / 10)
    t = (day - 1) / 4

    # --- moisture and drying through the match ---------------------------------------
    # Drying speed rises with heat/evaporation; clay holds water and slows it [CD, B9]
    k = (0.10 + 0.50 * ev) * (1.2 - 0.4 * cl)
    m = m0 * np.exp(-k * (day - 1))          # remaining moisture (0-1)
    dry = 1 - m

    # --- wear phases --------------------------------------------------------------------
    # Cracks open around day 4; heat brings breakup forward [ICC, CD]
    crack_phase = 1 / (1 + np.exp(-(day - (3.4 - 1.2 * (ev - 0.5))) * 1.7))
    crumble_phase = _clip(np.clip(t, 0, 1) ** 0.85 * (0.65 + 0.8 * ev))

    # --- cracking: swelling clay, low silt/sand, sodium swells without limit [B3, B9, CD] ---
    swell = _clip(sm * (0.55 + 0.45 * cl) * (0.75 + 0.5 * es)
                  * (1 - 0.4 * si - 0.25 * sa))
    crack_model = _clip(W['crack_gain'] * swell * dry * crack_phase)
    # Visible cracks before play are a FLOOR (they exist whatever the soil model says), and wear adds
    # to them. Grass can coexist with cracks, so cracks do not imply a dry pitch overall. [USER, B3, CD]
    pre = _clip(pre_cracks / 10)
    crack_n = _clip(pre + (1 - pre) * crack_model)

    # --- crumbling: non-swelling clay, silt, sand, weak Ca binding; grass binds it [B3, B9, CD] ---
    crumble_pot = _clip(0.40 * (1 - sm) + 0.27 * si + 0.18 * sa + 0.10 * (1 - ca))
    crumble_n = _clip(W['crumble_gain'] * crumble_pot * (1 - 0.45 * gr)
                      * crumble_phase * (0.4 + 0.6 * dry) * (1 + W['crack_edge'] * pre))

    # --- pace and bounce index -----------------------------------------------------------
    pace = (W['pace_base']
            + W['smectite_dry'] * sm * (0.5 + 0.5 * dry)
            + W['clay_amount'] * cl
            + W['na_mg_dry'] * es * dry
            + W['compaction'] * cp * (0.6 + 0.4 * dry)
            + W['firm_nonswelling'] * (1 - sm) * cp * (0.5 + 0.5 * dry)   # fades as crumbling takes over
            - W['silt_pen'] * si
            - W['organic_pen'] * org_excess
            - W['moist_soft'] * m * (1 - cp)
            + W['wide_crack_bonus'] * crack_n
            - W['crumble_pen'] * crumble_n)
    pace = _clip(pace, 0, 10)

    # --- seam movement: green grass plus moisture, fading as it browns and dries [ICC, CD] ---
    seam = 10 * _clip(gr ** 0.8 * m ** 0.7 * (1 - 0.5 * np.clip(t, 0, 1)))

    # --- spin: dust, roughness, crumbled surface, little grass; wide firm cracks = pace, not spin ---
    rough = 0.50 * crumble_n + 0.20 * dry * (1 - 0.6 * gr) + 0.15 * si + 0.15 * sa
    spin = 10 * _clip(1.3 * rough * (0.35 + 0.65 * crumble_phase) * (1 - 0.45 * crack_n))

    # --- variability (inconsistent bounce): cracks, crumbling, soft or unbound surface [ICC, B3] ---
    soft = _clip(org_excess + m * (1 - cp) * 0.6)
    balance = _clip(1 - abs(sm - 0.45) * 2)      # H1: mixed clay minerals -> batting-friendly
    variability = 10 * _clip(0.05 + 0.30 * crack_n + 0.40 * crumble_n + 0.15 * soft
                             - 0.10 * W['balance_bonus'] * balance)

    return dict(pace=pace, seam=seam, spin=spin, variability=variability,
                cracking=10 * crack_n, crumbling=10 * crumble_n)


def pitch_type(pace, seam, spin, variability, cracking=None):
    """Label using the five pitch-type definitions in the notes (Lokhande et al.).
    The cut-offs are my choice (the notes define the types in words only)."""
    pace, seam, spin, variability = [np.asarray(v, dtype=float) for v in (pace, seam, spin, variability)]
    flat = (variability <= 3.0) & (spin <= 3.5)
    if cracking is not None:                      # the notes define flat as minimal grass or cracks
        flat = flat & (np.asarray(cracking, dtype=float) <= 3.0)
    return np.select(
        [seam >= 5.5, pace <= 3.8, pace >= 6.8, flat],
        ['grassy', 'soft', 'hard', 'flat'], default='plain')