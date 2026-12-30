"""Generadores por estilo: riffs thrash metal y solos sobre una base armónica (compás 4/4)."""
import random
import re
from collections import Counter

from .analyzer import NOTE_NAMES, SCALES, detect_scale
from .generator import CHARACTERISTIC, FORMS, MAX_FRET, _bar_degrees, _to_fret, render_tab
from .thrashness import STYLES

STANDARD = [64, 59, 55, 50, 45, 40]
MAX_BARS = 64
SOLO_MAX_FRET = 19

THRASH_RHYTHMS = [
    [480] * 8,                                  # corcheas
    [240] * 16,                                 # semicorcheas
    [480, 240, 240] * 4,                        # galope
    [480, 480] + [240] * 4 + [480] * 4,         # mixto
    [960, 480, 480, 960, 480, 480],             # medio tiempo
    [240, 240, 480] * 4,                        # galope invertido
    [720, 720, 480] * 2,                        # 3-3-2
    [720] * 4 + [960],                          # 3-3-3-3-4
    [720, 240] * 4,                             # corchea con puntillo + semicorchea
    [240] * 4 + [-960] + [480] * 4,             # stop-start (negativo = silencio)
    [480] * 3 + [-480] + [480] * 3 + [-480],    # golpes con silencios
    [720, 240, 480, 480, 240, 240, 480, 480, 480],
    [240, 240, 480, 720, 240, 480, 720, 240, 480],
    [480, 480, 240, 240, 480, 960, 480, 480],
    [960, 240, 240, 480, 960, 480, 480],
]
SOLO_RHYTHMS = [
    [480] * 8,
    [240] * 4 + [480] * 6,
    [960, 480, 480, 240, 240, 240, 240, 480, 480],
    [1440, 480, 480, 480, 480, 480],
    [720, 240, 720, 240, 480, 480, 480, 480],
    [240] * 8 + [480] * 4,
]
SOLO_FINAL = [480, 480, 480, 480, 1920]
DEATH_RHYTHMS = [
    [240] * 16,
    [240] * 8 + [480] * 4,
    [480, 240, 240] * 4,
    [240] * 12 + [480, 480],
    [240] * 4 + [-960] + [480] * 4,
    [720, 240] * 4,
    [240, 240, 480] * 4,
]
HEAVY_RHYTHMS = [
    [480] * 8,
    [960, 480, 480, 960, 480, 480],
    [960, 960, 480, 480, 480, 480],
    [720, 720, 480] * 2,
    [480, 480, 960] * 2,
    [960] * 4,
    [480, 240, 240] + [480] * 5 + [240, 240],
]
NEO_RHYTHMS = [[240] * 16, [240] * 16, [480] * 8, [240] * 8 + [480] * 4]
STYLE_RHYTHMS = {"thrash": THRASH_RHYTHMS, "death": DEATH_RHYTHMS, "heavy": HEAVY_RHYTHMS,
                 "neoclassical": NEO_RHYTHMS}
MOVES = {"thrash": 0.5, "death": 0.4, "heavy": 0.5, "neoclassical": 0.0}  # prob. de que un compás cambie de raíz
STEPS, STEP_WEIGHTS = [-3, -2, -1, 0, 1, 2, 3], [1, 2, 5, 1, 5, 2, 1]  # pasos en grados de la escala
BASES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def _check(root_name, scale):
    if root_name not in NOTE_NAMES:
        raise ValueError(f"Nota raíz inválida: {root_name}")
    if scale not in SCALES:
        raise ValueError(f"Escala desconocida: {scale}")


def _result(measures, tempo, root_name, scale, tuning, structure):
    return {"tempo": tempo, "key": f"{root_name} {scale}", "tuning": tuning, "structure": structure,
            "measures": measures, "tab": render_tab(measures, tuning),
            "scale_bars": [k for k, m in enumerate(measures, 1) if m["characteristic"]]}


# ---------- Thrash ----------

def _accent_weights(scale):
    w = {}
    for iv in SCALES[scale]:
        if iv == 0:
            continue
        w[iv] = 4 if iv in CHARACTERISTIC.get(scale, []) else 2 if iv in (6, 7) else 1
    w.setdefault(6, 1)  # tritono como color cromático
    return w


def _thrash_bar(rhythm, root_pitch, tuning, weights, accent=(0.12, 0.55), dead=0.08, palm=1.0,
                chord=0.5, long_tech="tremolo", power=0.3, walk=0.2):
    ivs, ws = zip(*{**weights, 12: 1}.items())  # el 12 (octava) rompe la monotonía de la cuerda al aire
    mode = random.choices(["chug", "power", "walk"], [max(0.05, 1 - power - walk), power, walk])[0]
    walk_ivs = sorted({0, *weights})
    half, wpos, wdir = len(rhythm) // 2, 0, 1
    beats = []
    for i, ticks in enumerate(rhythm):
        if ticks < 0:
            beats.append({"rest": True, "ticks": -ticks, "notes": []})
            continue
        walking = mode == "walk" and i >= half  # la segunda mitad camina por la escala
        accent_hit = walking or (i > 0 and random.random() < (accent[1] if i >= len(rhythm) - 2 else accent[0]))
        if walking:
            wpos = max(0, min(len(walk_ivs) - 1, wpos + wdir))
            if wpos in (0, len(walk_ivs) - 1) or random.random() < 0.25:
                wdir = -wdir
            pitch = root_pitch + walk_ivs[wpos]
        else:
            pitch = root_pitch + (random.choices(ivs, ws)[0] if accent_hit else 0)
        s, f = _to_fret(pitch, tuning)
        tech = ["palm_mute"] if not accent_hit and random.random() < palm else []
        if not accent_hit and i > 0 and random.random() < dead:
            tech.append("dead")  # golpe fantasma entre chugs
        if accent_hit and ticks >= 960 and random.random() < 0.5:
            tech.append(long_tech)
        notes = [{"string": s, "fret": f, "pitch": pitch, "tech": tech}]
        if (mode == "power" and "dead" not in tech or accent_hit and random.random() < chord) and s > 1:
            f2 = pitch + 7 - tuning[s - 2]  # quinta
            if 0 <= f2 <= MAX_FRET:
                notes.append({"string": s - 1, "fret": f2, "pitch": pitch + 7, "tech": []})
        beats.append({"rest": False, "ticks": ticks, "notes": notes})
    # slide entre dos acentos seguidos sobre la misma cuerda
    for a, b in zip(beats, beats[1:]):
        if a["rest"] or b["rest"]:
            continue
        na, nb = a["notes"][0], b["notes"][0]
        if "palm_mute" in na["tech"] or "palm_mute" in nb["tech"]:
            continue
        if na["string"] == nb["string"] and na["fret"] != nb["fret"] and random.random() < 0.4:
            na["tech"].append("slide")
    return beats


def _neo_bar(rhythm, root_pitch, tuning, scale):
    """Compás neoclásico: escala, arpegio o secuencia por grados de la escala en registro agudo."""
    ivs = SCALES[scale]
    top = tuning[0] + SOLO_MAX_FRET
    pool = [p for p in range(root_pitch + 12, top + 1) if (p - root_pitch) % 12 in ivs]
    if len(pool) < 8:
        pool = [p for p in range(root_pitch, top + 1) if (p - root_pitch) % 12 in ivs]
    hi = len(pool) - 1
    tonics = [i for i, p in enumerate(pool) if (p - root_pitch) % 12 == 0]
    cur = random.choice(tonics[:2]) if tonics and random.random() < 0.7 else random.randrange(0, min(hi, 8) + 1)
    n = len(rhythm)
    kind = random.choice(["run", "arp", "seq"])
    idxs = []
    if kind == "run":
        d = random.choice([1, -1])
        for _ in range(n):
            idxs.append(cur)
            if random.random() < 0.15:
                d = -d
            if not 0 <= cur + d <= hi:
                d = -d
            cur += d
    else:
        pat = [0, 2, 4, 2] if kind == "arp" else [0, 1, 2]
        shift = random.choice([1, -1, 2])
        for i in range(n):
            ix, period = abs(cur + pat[i % len(pat)] + (i // len(pat)) * shift), 2 * hi
            ix %= period
            idxs.append(period - ix if ix > hi else ix)
    beats = []
    last = None
    for ticks, ix in zip(rhythm, idxs):
        if ticks < 0:
            beats.append({"rest": True, "ticks": -ticks, "notes": []})
            continue
        s, f = _to_fret(pool[ix], tuning, last, SOLO_MAX_FRET)
        last = (s, f if f else (last[1] if last else 5))
        beats.append({"rest": False, "ticks": ticks,
                      "notes": [{"string": s, "fret": f, "pitch": pool[ix], "tech": []}]})
    _solo_techniques(beats, set(pool))
    return beats


def style_weights(style, scale):
    """Pesos de los intervalos que se acentúan sobre la raíz según el estilo."""
    ivs = [iv for iv in SCALES[scale] if iv]
    if style == "death":
        w = {iv: 6 if iv in (1, 6) else 2 if iv in (3, 7) else 1 for iv in ivs}
        w.setdefault(6, 4)
        return w
    if style == "heavy":
        return {iv: {7: 4, 3: 3, 10: 2, 5: 2}.get(iv, 1) for iv in ivs}
    return _accent_weights(scale)


def bar_maker(style, scale):
    """Función (ritmo, raíz, cuerdas, pesos) -> beats para el estilo."""
    if style == "neoclassical":
        return lambda rhythm, root, tuning, weights: _neo_bar(rhythm, root, tuning, scale)
    kw = {"death": dict(accent=(0.25, 0.65), dead=0.15, chord=0.3, power=0.15, walk=0.15),
          "heavy": dict(accent=(0.35, 0.7), dead=0.0, palm=0.4, chord=0.7, long_tech="vibrato",
                        power=0.4, walk=0.3)}.get(style, {})
    return lambda rhythm, root, tuning, weights: _thrash_bar(rhythm, root, tuning, weights, **kw)


def make_thrash_riff(bars_per_riff, root_pitch, tuning, weights, rhythms=THRASH_RHYTHMS, bar=_thrash_bar,
                     harmonic=0.3, moves=0.0):
    rhythm, bars = random.choice(rhythms), []
    steps = [iv for iv in weights if iv in (1, 3, 5, 7, 8, 10)]  # grados a los que puede moverse la raíz
    for k in range(bars_per_riff):
        if k and random.random() < 0.3:
            rhythm = random.choice(rhythms)
        shift = random.choice(steps) if k and steps and random.random() < moves else 0
        bars.append(bar(rhythm, root_pitch + shift, tuning, weights))
    accents = [b["notes"][0] for b in bars[-1] if not b["rest"] and "palm_mute" not in b["notes"][0]["tech"]]
    if accents and random.random() < harmonic:
        accents[-1]["tech"].append("harmonic")  # pinch harmonic al cerrar el riff
    return bars


def chug_bar(pitch, tuning):
    """Un compás de corcheas con palm mute sobre una sola nota."""
    s, f = _to_fret(pitch, tuning)
    return [{"rest": False, "ticks": 480,
             "notes": [{"string": s, "fret": f, "pitch": pitch, "tech": ["palm_mute"]}]} for _ in range(8)]


def generate_thrash(root_name="E", scale="phrygian", bars_per_riff=4, tempo=None, tuning=None,
                    style="thrash") -> dict:
    _check(root_name, scale)
    tuning = list(tuning or STANDARD)
    low = tuning[-1]
    root_pitch = low + ((NOTE_NAMES.index(root_name) - low) % 12)
    weights = style_weights(style, scale)
    bar, rhythms = bar_maker(style, scale), STYLE_RHYTHMS[style]
    structure = random.choice(FORMS)
    riffs, measures = {}, []
    for lab in structure:
        if lab not in riffs:
            riffs[lab] = make_thrash_riff(bars_per_riff, root_pitch, tuning, weights, rhythms, bar,
                                          0.0 if style == "neoclassical" else 0.3, MOVES[style])
        for beats in riffs[lab]:
            measures.append({"label": lab, "beats": beats, **_bar_degrees(beats, root_pitch, scale)})
    tempo = tempo or random.randint(*STYLES[style]["tempo"])
    return _result(measures, tempo, root_name, scale, tuning, structure)


# ---------- Solo ----------

def parse_chord(text: str):
    m = re.fullmatch(r"([A-Ga-g])([#b]?)\S*", text.strip())
    if not m:
        raise ValueError(f"Acorde inválido: {text!r}")
    pc = (BASES[m.group(1).upper()] + {"#": 1, "b": -1, "": 0}[m.group(2)]) % 12
    return pc, text.strip()


def progression_from_track(song: dict, track_index: int, max_bars=16):
    tracks = song["tracks"]
    if not 0 <= track_index < len(tracks):
        raise ValueError("La pista elegida no existe")
    measures = tracks[track_index]["measures"]
    pitches = Counter(n["pitch"] for m in measures for b in m["beats"] for n in b["notes"])
    if not pitches:
        raise ValueError("La pista elegida no tiene notas")
    key, prog, prev = detect_scale(pitches), [], None
    for m in measures:
        if len(prog) >= max_bars:
            break
        ps = [n["pitch"] for b in m["beats"] for n in b["notes"]]
        if ps:
            prev = min(ps) % 12  # la nota más grave marca el acorde del compás
        if prev is not None:
            prog.append((prev, NOTE_NAMES[prev]))
    return prog, key


def _chord_tones(pc, scale_list):
    if pc not in scale_list:
        return {pc, (pc + 7) % 12}
    i, n = scale_list.index(pc), len(scale_list)
    return {scale_list[(i + k) % n] for k in ((0, 1, 3) if n == 5 else (0, 2, 4))}


def _solo_techniques(beats, pitches):
    """Legato, slides, bends al tono de la escala y vibrato en notas largas."""
    for b, nxt in zip(beats, beats[1:] + [None]):
        if b["rest"]:
            continue
        n = b["notes"][0]
        nn = nxt["notes"][0] if nxt and not nxt["rest"] else None
        same = nn is not None and nn["string"] == n["string"] and nn["fret"] != n["fret"]
        if same and b["ticks"] <= 480 and random.random() < 0.5:
            n["tech"].append("hammer")
        elif same and b["ticks"] >= 480 and abs(nn["fret"] - n["fret"]) >= 3 and random.random() < 0.3:
            n["tech"].append("slide")
        elif b["ticks"] >= 480 and n["string"] <= 3 and n["pitch"] + 2 in pitches and random.random() < 0.25:
            n["tech"].append("bend")
        elif b["ticks"] >= 960:
            n["tech"].append("vibrato")


def generate_solo(progression, root_pc, scale, tempo=None, tuning=None, repeats=1) -> dict:
    root_name = NOTE_NAMES[root_pc]
    _check(root_name, scale)
    if not progression:
        raise ValueError("Falta la progresión de acordes")
    chords = list(progression) * max(1, repeats)
    if len(chords) > MAX_BARS:
        raise ValueError(f"Máximo {MAX_BARS} compases")
    tuning = list(tuning or STANDARD)
    scale_list = [(root_pc + i) % 12 for i in SCALES[scale]]
    low = tuning[-1]
    base = low + ((root_pc - low) % 12) + 24  # registro típico de solo
    while base > tuning[0] + 5:
        base -= 12
    pool = [p for p in range(base - 2, base + 18) if p % 12 in scale_list and p <= tuning[0] + SOLO_MAX_FRET]

    cur, last, prev_rhythm, prev_steps, measures = len(pool) // 2, None, None, None, []
    for b, (pc, label) in enumerate(chords):
        final = b == len(chords) - 1
        tone_idx = [i for i, p in enumerate(pool) if p % 12 in _chord_tones(pc, scale_list)] or [cur]
        if final:
            rhythm = SOLO_FINAL
        elif prev_rhythm and random.random() < 0.6:
            rhythm = prev_rhythm
        else:
            rhythm = random.choice(SOLO_RHYTHMS)
        if prev_steps and len(prev_steps) == len(rhythm) - 1 and random.random() < 0.7:
            steps = [-s for s in prev_steps] if random.random() < 0.5 else prev_steps  # eco o respuesta
        else:
            steps = random.choices(STEPS, STEP_WEIGHTS, k=len(rhythm) - 1)
        cur = random.choice(sorted(tone_idx, key=lambda i: abs(i - cur))[:3])
        idxs = [cur]
        for st in steps:
            nxt = cur + st
            if not 0 <= nxt < len(pool):
                nxt = cur - st
            cur = min(len(pool) - 1, max(0, nxt))
            idxs.append(cur)
        if final:
            roots = [i for i, p in enumerate(pool) if p % 12 == root_pc]
            if roots:
                idxs[-1] = min(roots, key=lambda i: abs(i - idxs[-2]))
            cur = idxs[-1]
        beats = []
        for i, (ticks, ix) in enumerate(zip(rhythm, idxs)):
            if 0 < i < len(rhythm) - 1 and random.random() < 0.08:
                beats.append({"rest": True, "ticks": ticks, "notes": []})
                continue
            s, f = _to_fret(pool[ix], tuning, last, SOLO_MAX_FRET)
            last = (s, f if f else (last[1] if last else 5))
            beats.append({"rest": False, "ticks": ticks,
                          "notes": [{"string": s, "fret": f, "pitch": pool[ix], "tech": []}]})
        _solo_techniques(beats, set(pool))
        prev_rhythm, prev_steps = rhythm, steps
        measures.append({"label": label, "chord": label, "beats": beats, **_bar_degrees(beats, base, scale)})
    return _result(measures, tempo or 140, root_name, scale, tuning, " ".join(c[1] for c in progression))


# ---------- Plantilla desde una canción analizada ----------

MAX_TEMPLATE_BARS = 32


def generate_from_template(song: dict, track_index: int, mode_index=0, tempo=None) -> dict:
    """Riffs nuevos que siguen el modo y la progresión de graves (por compás) de una pista analizada."""
    from .reverse import MODES, ROMAN, bar_roots, detect_modes

    tracks = song["tracks"]
    if not 0 <= track_index < len(tracks):
        raise ValueError("La pista elegida no existe")
    track = tracks[track_index]
    if not any(not b["rest"] and b["notes"] for m in track["measures"] for b in m["beats"]):
        raise ValueError("La pista elegida no tiene notas")
    ranking = detect_modes(track)
    mode = ranking[max(0, min(mode_index, len(ranking) - 1))]
    roots = bar_roots(track, mode["root"])[:MAX_TEMPLATE_BARS]

    tuning = list(track["tuning"] or STANDARD)
    low = tuning[-1]
    tonic = low + ((mode["root"] - low) % 12)
    characteristic = (1, 6) if mode["scale"] in ("phrygian", "locrian", "phrygian_dominant") else ()
    weights = {iv: 4 if iv in characteristic else 2 if iv in (6, 7) else 1
               for iv in MODES[mode["scale"]][1] if iv}
    weights.setdefault(6, 1)

    cache, labels, measures = {}, {}, []
    for m, deg in zip(track["measures"], roots):
        if deg is None:
            beats, label = [{"rest": True, "ticks": 3840, "notes": []}], "-"
        else:
            key = (deg, tuple(b["ticks"] for b in m["beats"]))  # compases de origen iguales -> mismo riff
            if key not in cache:
                cache[key] = _thrash_bar(random.choice(THRASH_RHYTHMS), tonic + deg, tuning, weights)
            beats, label = cache[key], labels.setdefault(key, chr(ord("A") + len(labels) % 26))
        measures.append({"label": label, "beats": beats, **_bar_degrees(beats, tonic, mode["scale"])})

    prog = " ".join("-" if d is None else ROMAN[d] for d in roots[:16])
    return _result(measures, tempo or int(song.get("tempo") or 160), mode["root_name"], mode["scale"], tuning,
                   f"{mode['label']} · {prog}")


# ---------- Riffs sobre acordes escritos ----------

def _chord_third(text: str) -> int | None:
    """Intervalo de la 3ª del acorde escrito (3 menor, 4 mayor) o None si es una quinta (power chord)."""
    rest = text.strip()[1:].lstrip("#b")
    if rest.startswith("5"):
        return None
    return 3 if rest.startswith("m") and not rest.startswith("maj") else 4


def generate_riffs_on_chords(progression, scale=None, bars_per_chord=1, repeats=1, tempo=None, tuning=None,
                             style="thrash") -> dict:
    """Un riff rítmico por acorde: acentos en sus notas y color de la escala; el mismo acorde repite el riff."""
    chords = [parse_chord(c) for c in progression]
    if not chords:
        raise ValueError("Falta la progresión de acordes")
    if len(chords) * bars_per_chord * repeats > MAX_BARS:
        raise ValueError(f"Máximo {MAX_BARS} compases")
    first_third = _chord_third(chords[0][1])
    scale = scale or ("major" if first_third == 4 else {"neoclassical": "harmonic_minor",
                                                      "death": "phrygian"}.get(style, "minor"))
    if scale not in SCALES:
        raise ValueError(f"Escala desconocida: {scale}")
    tuning = list(tuning or STANDARD)
    low = tuning[-1]
    scale_pcs = {(chords[0][0] + i) % 12 for i in SCALES[scale]}

    cache, measures = {}, []
    for rep in range(repeats):
        for pc, text in chords:
            if text not in cache:
                third = _chord_third(text)
                tones = {7: 3, 12: 1} | ({third: 2} if third else {})
                weights = {iv: 1 for iv in range(1, 12) if (pc + iv) % 12 in scale_pcs}
                weights.update({iv: w for iv, w in tones.items() if iv < 12})
                root_pitch = low + ((pc - low) % 12)
                cache[text] = make_thrash_riff(bars_per_chord, root_pitch, tuning, weights, STYLE_RHYTHMS[style],
                                               bar_maker(style, scale), 0.0 if style == "neoclassical" else 0.3)
            root_pitch = low + ((pc - low) % 12)
            for beats in cache[text]:
                measures.append({"label": text, "chord": text, "beats": beats,
                                 **_bar_degrees(beats, root_pitch, scale)})
    return _result(measures, tempo or 140, NOTE_NAMES[chords[0][0]], scale, tuning,
                   " ".join(c[1] for c in chords))
