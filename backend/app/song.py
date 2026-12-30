"""Canción completa: secciones, cambios de compás y tempo, intros/finales, solo, bajo y batería."""
import random

from .analyzer import NOTE_NAMES, SCALES
from .generator import MAX_FRET, Profile, _bar_degrees, _gen_riff, _to_fret, render_tab, riff_to_bars
from .rhythm_section import BASS_TUNING, bass_bars, drum_bar
from .styles import (MOVES, STANDARD, STYLE_RHYTHMS, THRASH_RHYTHMS, _check, bar_maker, chug_bar,
                     generate_solo, make_thrash_riff, style_weights)
from .thrashness import STYLES

BAR = 3840
CLEAN_GUITAR = 27

SECTION_NAMES = {"intro": "Intro", "verse": "Verso", "prechorus": "Pre-estribillo",
                 "chorus": "Estribillo", "interlude": "Interludio", "bridge": "Puente",
                 "solo": "Solo", "breakdown": "Breakdown", "outro": "Final"}
FULL_FORMS = [
    ["intro", "verse", "prechorus", "chorus", "verse", "prechorus", "chorus", "bridge", "solo",
     "breakdown", "chorus", "outro"],
    ["intro", "verse", "chorus", "interlude", "verse", "chorus", "solo", "breakdown", "chorus", "outro"],
    ["intro", "verse", "chorus", "verse", "chorus", "bridge", "solo", "chorus", "outro"],
    ["intro", "verse", "prechorus", "chorus", "verse", "prechorus", "chorus", "solo", "interlude",
     "breakdown", "chorus", "outro"],
    ["intro", "verse", "verse", "chorus", "bridge", "solo", "breakdown", "chorus", "outro"],
]
SECTION_REPEATS = {"intro": 1, "verse": 2, "prechorus": 1, "chorus": 2, "interlude": 1,
                   "bridge": 2, "breakdown": 2, "outro": 1}
SECTION_DRUMS = {"intro": ["half"], "verse": ["thrash", "skank", "dbeat"],
                 "prechorus": ["dbeat"], "chorus": ["thrash", "dbeat", "double"],
                 "interlude": ["half"], "bridge": ["half", "dbeat"], "solo": ["thrash", "double"],
                 "breakdown": ["breakdown"], "outro": ["blast", "double"]}
SECTION_BASS = {"verse": ["double"], "prechorus": ["pick16", "double"], "chorus": ["double", "pick16"],
                "bridge": ["double"], "breakdown": ["double"], "intro": ["double"], "outro": ["double"]}

BREAKDOWN_RHYTHMS = [
    [240, 240, 480, 960, 240, 240, 480, 960],
    [480, 480, 960, 480, 480, 960],
    [240] * 6 + [480] * 5,
    [240] * 4 + [960] + [240] * 4 + [960],
]
ODD_RHYTHMS = {
    (7, 8): [[480] * 7, [480] * 4 + [240, 240, 480, 480], [480, 240, 240, 480, 240, 240, 480, 480, 480],
             [240] * 14],
    (6, 8): [[480] * 6, [480, 240, 240] * 3, [720] * 4, [240] * 12],
    (3, 4): [[480] * 6, [480, 240, 240] * 3, [240] * 12, [960, 480, 480, 960]],
}
BRIDGE_METERS = [(4, 4)] * 8 + [(7, 8), (6, 8)]  # el compás impar es la excepción
# (ritmo, patrón de batería) de los 4 compases de la intro que construye tensión
BUILD = [([960] * 4, "build_q"), ([480] * 8, "build_e"), ([240] * 16, "double"),
         ([240] * 12 + [480, 480], "double")]


def _rest(ticks):
    return [{"rest": True, "ticks": ticks, "notes": []}]


def _note(pitch, tuning, last=None, tech=None):
    s, f = _to_fret(pitch, tuning, last)
    return (s, f if f else (last[1] if last else 3)), {"string": s, "fret": f, "pitch": pitch,
                                                       "tech": list(tech or [])}


def _chug(pitch, tuning, rhythm, plain_tail=0):
    """Notas repetidas con palm mute; los negativos son silencios."""
    beats = []
    for i, t in enumerate(rhythm):
        if t < 0:
            beats.append(_rest(-t)[0])
            continue
        plain = plain_tail and i >= len(rhythm) - plain_tail
        beats.append({"rest": False, "ticks": t,
                      "notes": [_note(pitch, tuning, tech=[] if plain else ["palm_mute"])[1]]})
    return beats


def _chord(pitch, tuning, intervals, ticks, tech=None):
    s, _ = _to_fret(pitch, tuning)
    notes = []
    for k, iv in enumerate(intervals):
        string = s - k
        fret = pitch + iv - tuning[string - 1] if string >= 1 else -1
        if 0 <= fret <= MAX_FRET:
            notes.append({"string": string, "fret": fret, "pitch": pitch + iv,
                          "tech": list(tech or []) if k == 0 else []})
    return {"rest": False, "ticks": ticks, "notes": notes}


def _arpeggio(pitch, tuning, ticks, third):
    t = third
    cycle = random.choice([[0, 7, 12, 12 + t, 12, 7], [0, t, 7, 12, 7, t], [0, 7, 12, 7],
                           [0, 7, 12 + t, 12, 12 + t, 7], [12 + t, 12, 7, 0, 7, 12], [0, t, 7, t]])
    dur = random.choice([480, 480, 240])
    last, beats = None, []
    for i in range(ticks // dur):
        last, n = _note(pitch + cycle[i % len(cycle)], tuning, last)
        beats.append({"rest": False, "ticks": dur, "notes": [n]})
    return beats


def _low_pitch(beats, default):
    return min((n["pitch"] for b in beats for n in b["notes"]), default=default)


def generate_full_song(style="thrash", root_name="E", scale=None, riff_bars=4, tempo=None,
                       profile: Profile | None = None, quality="thrash") -> dict:
    if style == "reference":
        if profile is None or profile.empty():
            raise ValueError("Elige al menos una canción de referencia")
        if profile.measure_ticks.most_common(1)[0][0] != BAR:
            raise ValueError("Las referencias no están en 4/4")
        scale = scale or profile.scales.most_common(1)[0][0]
        tuning = list(profile.tunings.most_common(1)[0][0])
        tempo = tempo or (int(random.choice(profile.tempos)) if profile.tempos else 120)
    elif style == "thrash":
        scale = scale or STYLES[quality]["scale"]
        tuning = list(STANDARD)
        tempo = tempo or random.randint(*STYLES[quality]["tempo"])
    else:
        raise ValueError(f"Estilo desconocido: {style}")
    _check(root_name, scale)

    root_pc = NOTE_NAMES.index(root_name)
    low = tuning[-1]
    root_pitch = low + ((root_pc - low) % 12)
    weights = style_weights(quality, scale)
    bar = bar_maker(quality, scale)
    harmonic = 0.0 if quality == "neoclassical" else 0.3
    base_rhythms = STYLE_RHYTHMS[quality]
    third = 3 if 3 in SCALES[scale] else 4

    def new_riff(kind, time=(4, 4)):
        n = max(2, riff_bars // 2) if kind == "prechorus" else riff_bars
        if style == "reference":
            return riff_to_bars(_gen_riff(profile, n, BAR, SCALES[scale]), root_pitch, tuning)
        if time != (4, 4):
            rhythms = ODD_RHYTHMS[time]
        elif kind == "breakdown":
            rhythms = BREAKDOWN_RHYTHMS
        elif quality != "thrash":
            rhythms = base_rhythms
        elif kind == "bridge":
            rhythms = [THRASH_RHYTHMS[4], THRASH_RHYTHMS[0]]
        elif kind == "prechorus":
            rhythms = [THRASH_RHYTHMS[1], THRASH_RHYTHMS[2], THRASH_RHYTHMS[0]]
        else:
            rhythms = THRASH_RHYTHMS
        return make_thrash_riff(n, root_pitch, tuning, weights, rhythms, bar, harmonic, MOVES[quality])

    riffs = {}

    def get_riff(kind, time=(4, 4)):
        if kind not in riffs:
            riffs[kind] = new_riff(kind, time)
        return riffs[kind]

    rhythm, clean, lead, drums, plans, display, sections, bar_tempos = [], [], [], [], [], [], [], []
    state = {"tempo": tempo}

    def add(label, beats, drum, time=(4, 4), clean_beats=None, lead_beats=None, bass="double",
            bar_tempo=None, shown=None):
        ticks = time[0] * BAR // time[1]
        meas = {"beats": beats, "time": list(time), "section": label}
        t = bar_tempo or tempo
        if t != state["tempo"]:
            meas["tempo"], state["tempo"] = t, t
        rhythm.append(meas)
        clean.append({"beats": clean_beats or _rest(ticks)})
        lead.append({"beats": lead_beats or _rest(ticks)})
        drums.append(drum)
        plans.append(bass if isinstance(bass, dict) else {"mode": bass})
        bar_tempos.append(t)
        if shown is None:
            shown = {"label": label, "beats": clean_beats or beats,
                     **_bar_degrees(clean_beats or beats, root_pitch, scale)}
        shown["meter"] = f"{time[0]}/{time[1]}"
        shown["section"] = label
        display.append(shown)

    form = random.choice(FULL_FORMS)
    for idx, sec in enumerate(form):
        name, start = SECTION_NAMES[sec], len(rhythm) + 1
        pat = random.choice(SECTION_DRUMS[sec])

        def d(**kw):
            return {"pattern": pat, **kw}

        if sec == "solo":
            chorus = get_riff("chorus")
            lows = [_low_pitch(bar, root_pitch) for bar in chorus]
            prog = [(p % 12, NOTE_NAMES[p % 12]) for p in lows]
            solo = generate_solo(prog, root_pc, scale, tuning=tuning, repeats=2)["measures"]
            for p, m in zip(lows * 2, solo):
                m["label"] = name
                add(name, chug_bar(p, tuning), d(), lead_beats=m["beats"], shown=m)
        elif sec == "intro":
            base = get_riff("intro")
            lows = [_low_pitch(bar, root_pitch) for bar in base]
            variant = random.choice(["clean", "dist_arp", "build", "riff", "melody", "stabs", "drums"])
            if variant == "build":  # un riff que sube de densidad hasta el golpe
                for k, (rh, pname) in enumerate(BUILD):
                    add(name, _chug(lows[0], tuning, rh, plain_tail=2 if k == 3 else 0),
                        {"pattern": pname, **({"fill": "roll"} if k == 3 else {})})
            else:
                for k in range(2):
                    p = lows[k % len(lows)]
                    if variant == "clean":  # acordes limpios en una pista aparte
                        shape = random.choice([(0, 7, 12, 12 + third), (0, 7, 12), (0, 7, 12 + third)])
                        split = random.choice([1, 2, 4])
                        cb = [_chord(p, tuning, shape, BAR // split) for _ in range(split)]
                        add(name, _rest(BAR), {"silent": True}, clean_beats=cb)
                    elif variant == "dist_arp":  # arpegio con distorsión
                        add(name, _arpeggio(p + 12, tuning, BAR, third), d(accents=False))
                    elif variant == "riff":  # chug sobre la raíz antes del riff
                        add(name, _chug(p, tuning, random.choice(base_rhythms)), d())
                    elif variant == "melody":  # melodía limpia por la escala
                        pool = [q for q in range(root_pitch + 12, root_pitch + 31)
                                if (q - root_pitch) % 12 in SCALES[scale]]
                        i, last, cb = random.randrange(0, 3), None, []
                        for _ in range(8):
                            last, n = _note(pool[i], tuning, last)
                            cb.append({"rest": False, "ticks": 480, "notes": [n]})
                            i = min(len(pool) - 1, max(0, i + random.choice([-2, -1, -1, 1, 1, 2])))
                        add(name, _rest(BAR), {"silent": True}, clean_beats=cb)
                    elif variant == "stabs":  # golpes de acorde con silencios
                        hits = random.choice([[480, -480, 480, -480, 240, 240, -480, 960], [960, -960, 960, -960],
                                              [720, -240, 720, -240, 480, -480, 480, -480]])
                        add(name, [_rest(-t)[0] if t < 0 else _chord(p, tuning, (0, 7, 12), t) for t in hits],
                            d(accents=False))
                    else:  # solo batería
                        add(name, _rest(BAR), d(accents=False))
                for beats in base:
                    add(name, beats, d())
        elif sec == "interlude":
            time = random.choice([(4, 4)] * 6 + [(3, 4)]) if style == "thrash" else (4, 4)
            ticks = time[0] * BAR // time[1]
            for p in [_low_pitch(bar, root_pitch) for bar in get_riff("chorus")]:
                add(name, _rest(ticks), d(), time, clean_beats=_arpeggio(p + 12, tuning, ticks, third),
                    bass={"mode": "root", "pitch": p})
        elif sec == "bridge":
            time = random.choice(BRIDGE_METERS) if style == "thrash" else (4, 4)
            bars = get_riff("bridge", time)
            # acelera o frena, un solo cambio por repetición
            delta = random.choice([0, 0, 0, 1, -1]) * random.randint(15, 30)
            for rep in range(SECTION_REPEATS[sec]):
                bt = max(60, min(320, round(tempo + delta * (rep + 1) / SECTION_REPEATS[sec])))
                for beats in bars:
                    add(name, beats, d(), time, bar_tempo=bt)
        elif sec == "outro":
            base = get_riff("intro")
            for beats in base:
                add(name, beats, d())
            if random.random() < 0.6:  # stop: silencio y golpe final
                p = _low_pitch(base[0], root_pitch)
                add(name, _chug(p, tuning, [480] * 4 + [-1920]), d(cut=8))
                add(name, [_chord(p, tuning, (0, 7, 12), BAR, ["vibrato"])], d())
        else:
            bm = random.choice(SECTION_BASS[sec])
            for _ in range(SECTION_REPEATS[sec]):
                for beats in get_riff(sec):
                    add(name, beats, d(), bass=bm)

        count, last_section = len(rhythm) - start + 1, idx == len(form) - 1
        if not drums[start - 1].get("silent"):
            drums[start - 1].setdefault("crash", True)
        if not drums[-1].get("silent"):
            if last_section:
                drums[-1]["ending"] = True
            else:
                drums[-1].setdefault("fill", "roll" if sec == "prechorus" else "riff")
        if not last_section and plans[-1]["mode"] != "root" and random.random() < 0.7:
            plans[-1]["fill"] = True  # el bajo cierra la sección con un fill
        first_t, last_t = bar_tempos[start - 1], bar_tempos[-1]
        sections.append({"name": name, "start": start, "length": count,
                         "time": display[start - 1]["meter"],
                         **({"tempo": f"{first_t} → {last_t}"} if first_t != last_t else {})})

    times = [m["time"] for m in rhythm]
    tracks = [
        {"name": "Guitarra rítmica", "kind": "guitar", "tuning": tuning, "measures": rhythm},
        {"name": "Guitarra solista", "kind": "guitar", "tuning": tuning, "measures": lead},
    ]
    if any(not b["rest"] for m in clean for b in m["beats"]):
        tracks.append({"name": "Guitarra limpia", "kind": "guitar", "tuning": tuning,
                       "instrument": CLEAN_GUITAR, "measures": clean})
    tracks += [
        {"name": "Bajo", "kind": "bass", "tuning": BASS_TUNING,
         "measures": bass_bars([m["beats"] for m in rhythm], plans, times, scale)},
        {"name": "Batería", "kind": "drums", "tuning": [0] * 6,
         "measures": [drum_bar(t, spec, m["beats"]) for t, spec, m in zip(times, drums, rhythm)]},
    ]
    return {
        "tempo": tempo, "key": f"{root_name} {scale}", "tuning": tuning,
        "structure": " · ".join(s["name"] for s in sections),
        "measures": display, "tab": render_tab(display, tuning), "sections": sections,
        "scale_bars": [k for k, m in enumerate(display, 1) if m.get("characteristic")],
        "tracks": tracks,
    }
