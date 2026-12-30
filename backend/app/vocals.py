"""Melodía vocal sobre una idea: frases cantables (pregunta/respuesta) que siguen la armonía de la guitarra."""
import copy
import random

from .accompany import VOICE_NAME, bar_ticks, ensure_tracks, guitar_bars, time_of
from .analyzer import NOTE_NAMES
from .generator import _to_fret, render_tab
from .reverse import MODES, detect_modes
from .solos import SOLO_STYLES, build_plan
from .styles import STANDARD

VOICE_PROGRAM = 53  # "Voice Oohs" en General MIDI
MAX_FRET = 22
WINDOW = 7  # la melodía se mueve en +-7 semitonos del centro del registro

REGISTERS = {
    "low": ("Grave (barítono)", 57),
    "mid": ("Medio (tenor / mezzo)", 64),
    "high": ("Agudo (soprano / tenor alto)", 71),
}
VOICE_STYLES = {
    "ballad": {"label": "Balada (notas largas)", "density": 0.3, "repeat": 0.1, "leap": 0.08, "breath": 960, "phrase": 4},
    "melodic": {"label": "Melódica", "density": 0.55, "repeat": 0.15, "leap": 0.18, "breath": 480, "phrase": 2},
    "rock": {"label": "Rock directo", "density": 0.75, "repeat": 0.3, "leap": 0.12, "breath": 480, "phrase": 2},
    "metal": {"label": "Metal (agresiva, notas repetidas)", "density": 0.9, "repeat": 0.45, "leap": 0.1, "breath": 480, "phrase": 2},
}
DURATIONS = (240, 480, 720, 960, 1440, 1920)
SUNG = ("verso", "estribillo", "coro", "verse", "chorus")  # secciones donde canta la voz
LIFTED = ("estribillo", "coro", "chorus")  # el estribillo se canta más agudo


def _is_sung(name):
    return name is None or any(k in name.lower() for k in SUNG)


def _blocks(idea, n):
    """(nombre, desde, hasta) de cada sección; sin secciones cantables, toda la idea es un bloque."""
    blocks = [(s["name"], max(0, s["start"] - 1), min(n, s["start"] - 1 + s["length"]))
              for s in idea.get("sections") or []]
    if not any(_is_sung(b[0]) for b in blocks):
        return [(None, 0, n)]
    return blocks


def _name(p: int) -> str:
    return f"{NOTE_NAMES[p % 12]}{p // 12 - 1}"


def _rhythm(total, density, long_end):
    out, left = [], total
    while left > 0:
        opts = [d for d in DURATIONS if d <= left]
        weights = {240: density ** 2 * 2, 480: density * 3, 720: 1, 960: (1 - density) * 3 + 1,
                   1440: (1 - density) * 1.5, 1920: (1 - density) * 2}
        out.append(random.choices(opts, [weights[d] + 0.01 for d in opts])[0])
        left -= out[-1]
    while long_end and len(out) > 1 and out[-1] < 960:
        last = out.pop()
        out[-1] += last
    return out


def _pool(scale_root, scale, center):
    pcs = {(scale_root + i) % 12 for i in MODES[scale][1]}
    return [p for p in range(center - WINDOW, center + WINDOW + 1) if p % 12 in pcs]


def _steps(count, cfg, prev_step=0):
    """Pasos en índices de la escala: casi siempre por grado conjunto; tras un salto se vuelve en sentido contrario."""
    out = []
    for _ in range(count):
        if abs(prev_step) >= 3:
            step = -1 if prev_step > 0 else 1
            step *= random.choice([1, 1, 2])
        else:
            choices = [-3, -2, -1, 0, 1, 2, 3]
            weights = [cfg["leap"], 2.5, 4, 6 * cfg["repeat"] + 0.2, 4, 2.5, cfg["leap"]]
            step = random.choices(choices, weights)[0]
        out.append(step)
        prev_step = step
    return out


def _sing_bar(pool, tone_pcs, rhythm, steps, prev, target_pcs, lead_rest):
    near = lambda p, idx: min(idx, key=lambda i: abs(pool[i] - p))  # noqa: E731
    chord_idx = [i for i, p in enumerate(pool) if p % 12 in tone_pcs] or list(range(len(pool)))
    cur = near(prev, range(len(pool)))
    notes, pos = [], 0
    for k, d in enumerate(rhythm):
        if k == 0 and lead_rest:
            notes.append(None)
            pos += d
            continue
        cur = max(0, min(len(pool) - 1, cur + steps[k % len(steps)]))
        strong = pos % 960 == 0 or d >= 960
        if strong and random.random() < 0.85:
            n = near(pool[cur], chord_idx)
            if abs(n - cur) <= 2:
                cur = n
        notes.append(cur)
        pos += d
    sung = [i for i, n in enumerate(notes) if n is not None]
    if target_pcs and sung:
        cands = [i for i, p in enumerate(pool) if p % 12 in target_pcs]
        if cands:
            notes[sung[-1]] = near(pool[notes[sung[-1]]], cands)
    return [None if n is None else pool[n] for n in notes]


def _span_ok(vals):
    return not vals or max(vals) - min(vals) <= 14


def _compose(plan, times, ticks, cfg, center):
    n = len(plan)
    plen = cfg["phrase"]
    measures, phrases, prev_pitch, last_fret = [], [], center, None
    cache = {}  # compás dentro de la frase -> (ritmo, pasos) de la frase anterior
    for start in range(0, n, plen):
        idxs = list(range(start, min(n, start + plen)))
        p_idx, final_phrase = start // plen, start + plen >= n
        question = p_idx % 2 == 0 and not final_phrase
        shift = [-2, 0, 2, 0][p_idx % 4]
        echo = p_idx % 2 == 1 and cache and random.random() < 0.75
        new_cache, phrase_notes = {}, []
        for k, i in enumerate(idxs):
            total = ticks[i]
            chord = plan[i]
            last_bar = k == len(idxs) - 1
            if chord["silent"]:
                measures.append({"time": list(times[i]), "beats": [{"rest": True, "ticks": total, "notes": []}]})
                continue
            breath = cfg["breath"] if last_bar and not (final_phrase and i == n - 1) and total >= 1920 else 0
            lead = k == 0 and random.random() < 0.3 and total >= 1920
            rest_ticks = breath + (480 if lead else 0)
            need = total - rest_ticks
            if echo and k in cache and not last_bar and sum(cache[k][0]) == need:
                rhythm, steps = cache[k]
            else:
                rhythm = _rhythm(need, cfg["density"], last_bar)
                steps = _steps(max(1, len(rhythm)), cfg)
            new_cache[k] = (rhythm, steps)
            if lead:
                rhythm = [480] + rhythm
            tone_pcs = {(chord["root_pc"] + t) % 12 for t in chord["tones"]}
            pool = _pool(chord["scale_root"], chord["scale"], center + shift)
            target = None
            if last_bar:
                root = {chord["root_pc"] % 12}
                third = {(chord["root_pc"] + t) % 12 for t in chord["tones"] if t in (3, 4, 7)}
                target = root if (not question) else (third or root)
            best = None
            for _ in range(8):
                notes = _sing_bar(pool, tone_pcs, rhythm, steps, prev_pitch, target, lead)
                vals = [p for p in notes if p is not None]
                if best is None or (max(vals) - min(vals) if vals else 0) < best[0]:
                    best = (max(vals) - min(vals) if vals else 0, notes)
                if _span_ok(vals):
                    break
            notes = best[1]
            beats = []
            for p, d in zip(notes, rhythm):
                if p is None:
                    beats.append({"rest": True, "ticks": d, "notes": []})
                    continue
                s, f = _to_fret(p, STANDARD, last_fret, MAX_FRET)
                last_fret = (s, f if f else (last_fret[1] if last_fret else 5))
                beats.append({"rest": False, "ticks": d, "notes": [{
                    "string": s, "fret": f, "pitch": p, "tech": ["vibrato"] if d >= 1440 else []}]})
                prev_pitch = p
            if breath:
                beats.append({"rest": True, "ticks": breath, "notes": []})
            measures.append({"time": list(times[i]), "beats": beats})
            phrase_notes += [b["notes"][0]["pitch"] for b in beats if not b["rest"]]
        cache = new_cache
        phrases.append(_describe(idxs, plan, phrase_notes, question, final_phrase))
    return measures, phrases


def _describe(idxs, plan, notes, question, final):
    a, b = idxs[0] + 1, idxs[-1] + 1
    chord = plan[idxs[-1]]
    role = "Pregunta" if question else "Respuesta"
    if not notes:
        return {"from": a, "to": b, "role": "Instrumental", "syllables": 0, "why": "Sin voz: la guitarra está en silencio."}
    end = notes[-1]
    rel = (end - chord["root_pc"]) % 12
    label = {0: "la raíz", 3: "la 3ª", 4: "la 3ª", 7: "la 5ª"}.get(rel)
    where = f"{label} de {chord['name']}" if label else f"la nota {_name(end)} (de paso) sobre {chord['name']}"
    mood = ("queda abierta, como una pregunta que pide respuesta" if question
            else "se asienta en la raíz y cierra la idea" if rel == 0 else "cierra con una nota estable")
    tail = " Cierra la melodía de la sección." if final else ""
    return {"from": a, "to": b, "role": role, "syllables": len(notes),
            "range": f"{_name(min(notes))}–{_name(max(notes))}",
            "why": f"Termina en {where}: {mood}.{tail}"}


def score_vocal(measures, plan):
    notes, strong, on_tone, total_t, rest_t = [], 0, 0, 0, 0
    sigs = {}
    for m, ch in zip(measures, plan):
        tones = {(ch["root_pc"] + t) % 12 for t in ch["tones"]}
        pos, sig = 0, []
        for b in m["beats"]:
            total_t += b["ticks"]
            if b["rest"]:
                rest_t += b["ticks"]
            else:
                p = b["notes"][0]["pitch"]
                notes.append(p)
                sig.append(b["ticks"])
                if pos % 960 == 0 or b["ticks"] >= 960:
                    strong += 1
                    on_tone += p % 12 in tones
            pos += b["ticks"]
        if sig:
            sigs[tuple(sig)] = sigs.get(tuple(sig), 0) + 1
    ivs = [abs(a - b) for a, b in zip(notes, notes[1:])]
    smooth = sum(i <= 4 for i in ivs) / max(1, len(ivs))
    support = on_tone / max(1, strong)
    breath = rest_t / max(1, total_t)
    span = (max(notes) - min(notes)) if notes else 0
    repeated = sum(c - 1 for c in sigs.values()) / max(1, len(measures))
    variety = len(set(notes))

    def ramp(x, lo, hi):
        return min(1.0, max(0.0, (x - lo) / (hi - lo)))

    parts = [
        ("cantabilidad", 25, ramp(smooth, 0.5, 0.9), f"{round(smooth * 100)}% de los saltos son de 4 semitonos o menos (ideal 90%)"),
        ("apoyo en el acorde", 25, ramp(support, 0.4, 0.8), f"{round(support * 100)}% de las notas largas o en tiempo fuerte son del acorde"),
        ("respiración", 15, 1.0 if 0.08 <= breath <= 0.3 else 0.4, f"{round(breath * 100)}% de silencio (ideal 8-30%)"),
        ("rango", 15, 1.0 if span <= 12 else ramp(17 - span, 0, 5), f"extensión de {span} semitonos (cómodo hasta 12)"),
        ("identidad", 10, 1.0 if 0.3 <= repeated <= 0.7 else 0.5, f"{round(repeated * 100)}% de compases repiten su ritmo (ideal 30-70%)"),
        ("variedad", 10, ramp(variety, 3, 7), f"{variety} notas distintas (ideal 7+)"),
    ]
    details = [{"name": n, "score": round(s * w), "max": w, "hint": h} for n, w, s, h in parts]
    return {"score": sum(d["score"] for d in details), "details": details, "label": "Calidad de la melodía"}


def add_vocal_melody(idea, style="melodic", register="mid", candidates=6) -> dict:
    if style not in VOICE_STYLES or register not in REGISTERS:
        raise ValueError("Estilo o registro de voz desconocido")
    bars = guitar_bars(idea)
    if not any(not b["rest"] for m in bars for b in m["beats"]):
        raise ValueError("La idea no tiene notas de guitarra para seguir")
    cfg = VOICE_STYLES[style]
    track = {"measures": bars}
    mode = detect_modes(track)[0]
    plan_cfg = {**SOLO_STYLES["melodic"], "static_pent": False}
    plan = build_plan(track, mode, plan_cfg, 1, len(bars))
    times = [time_of(m) for m in bars]
    ticks = [bar_ticks(m) for m in bars]
    center = REGISTERS[register][1]

    measures, phrases, sung_m, sung_plan, cache = [], [], [], [], {}
    for name, a, b in _blocks(idea, len(bars)):
        if not _is_sung(name):
            measures += [{"time": list(times[i]), "beats": [{"rest": True, "ticks": ticks[i], "notes": []}]}
                         for i in range(a, b)]
            continue
        sig = (name, tuple((c["root_pc"], c["silent"], t) for c, t in zip(plan[a:b], ticks[a:b])))
        if sig not in cache:  # la misma sección con la misma armónía repite su melodía
            lift = 2 if name and any(k in name.lower() for k in LIFTED) else 0
            best = None
            for _ in range(max(1, min(candidates, 30))):
                ms, ph = _compose(plan[a:b], times[a:b], ticks[a:b], cfg, center + lift)
                sc = score_vocal(ms, plan[a:b])["score"]
                if best is None or sc > best[0]:
                    best = (sc, ms, ph)
            cache[sig] = best[1:]
        ms, ph = copy.deepcopy(cache[sig])
        measures += ms
        sung_m += ms
        sung_plan += plan[a:b]
        phrases += [{**p, "from": p["from"] + a, "to": p["to"] + a, **({"section": name} if name else {})}
                    for p in ph]
    scored = score_vocal(sung_m, sung_plan)

    out = copy.deepcopy(idea)
    tracks = [t for t in ensure_tracks(idea) if t.get("name") != VOICE_NAME]
    tracks.append({"name": VOICE_NAME, "kind": "guitar", "instrument": VOICE_PROGRAM,
                   "tuning": list(STANDARD), "measures": measures})
    out["tracks"] = tracks
    out["vocal"] = {
        "style": VOICE_STYLES[style]["label"], "register": REGISTERS[register][0],
        "key": f"{mode['root_name']} {mode['label'].lower()}", "phrases": phrases, "score": scored,
        "notes": [" ".join(("–" if b["rest"] else _name(b["notes"][0]["pitch"])) + f"({b['ticks'] / 960:g})"
                           for b in m["beats"]) for m in measures],
        "tab": render_tab(measures, STANDARD),
    }
    return out
