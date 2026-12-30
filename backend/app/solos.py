"""Solos sobre una base: analiza la base y compone un solo con escala por acorde, motivos y variación."""
import random
from collections import Counter

from .analyzer import NOTE_NAMES, analyze_structure
from .generator import _bar_degrees, _to_fret, render_tab
from .reverse import MINORISH, MODES, ROMAN, bar_roots, detect_modes
from .styles import STANDARD

MAX_SOLO_BARS = 64
MAX_FRET = 22
STEP_CHOICES = [-3, -2, -1, 0, 1, 2, 3]

DIFFICULTY = {"easy": {"span": 5, "density": 0.6}, "medium": {"span": 7, "density": 0.85},
              "hard": {"span": 9, "density": 1.0}}

# Por estilo: densidad rítmica, pesos de pasos melódicos, probabilidades de recursos y reglas de escala
SOLO_STYLES = {
    "metal": {"label": "Metal melódico", "density": 0.75, "steps": [1, 2, 5, 1, 5, 2, 1], "arp": 0.2,
              "approach": 0.25, "rest": 0.1, "static_pent": True, "harmonic_v": True, "harmonic_tonic": False,
              "blues": False, "tech": {"hammer": 0.35, "slide": 0.2, "bend": 0.25, "vibrato": 0.6, "harmonic": 0.05}},
    "neoclassical": {"label": "Neoclásico", "density": 0.9, "steps": [0, 1, 6, 0, 6, 1, 0], "arp": 0.45,
                     "approach": 0.15, "rest": 0.05, "static_pent": False, "harmonic_v": True,
                     "harmonic_tonic": True, "blues": False,
                     "tech": {"hammer": 0.5, "slide": 0.1, "bend": 0.1, "vibrato": 0.5, "harmonic": 0.03}},
    "blues": {"label": "Blues rock", "density": 0.45, "steps": [2, 3, 3, 1, 3, 3, 2], "arp": 0.05,
              "approach": 0.15, "rest": 0.2, "static_pent": True, "harmonic_v": False, "harmonic_tonic": False,
              "blues": True, "tech": {"hammer": 0.3, "slide": 0.3, "bend": 0.5, "vibrato": 0.7, "harmonic": 0.0}},
    "melodic": {"label": "Melódico (lento y cantado)", "density": 0.5, "steps": [1, 3, 4, 1, 4, 3, 1], "arp": 0.15,
                "approach": 0.1, "rest": 0.15, "static_pent": False, "harmonic_v": True, "harmonic_tonic": False,
                "blues": False, "tech": {"hammer": 0.2, "slide": 0.3, "bend": 0.3, "vibrato": 0.8, "harmonic": 0.0}},
}

PATTERNS = [([960], lambda d: (1 - d) * 3 + 0.2), ([480, 480], lambda d: 2), ([480, 240, 240], lambda d: d * 2),
            ([240, 240, 480], lambda d: d * 1.5), ([240] * 4, lambda d: d * d * 3), ([720, 240], lambda d: 1)]


def _kind(t):
    return t.get("kind") or ("bass" if len(t["tuning"]) <= 4 else "guitar")


def _track(song, index):
    if not 0 <= index < len(song["tracks"]):
        raise ValueError("La pista elegida no existe")
    t = song["tracks"][index]
    if not any(not b["rest"] for m in t["measures"] for b in m["beats"]):
        raise ValueError("La pista elegida no tiene notas")
    return t


# ---------- Análisis de la base ----------

def _chord_of(measure, root_pc, deg, mode_ivs):
    w = Counter()
    for b in measure["beats"]:
        if not b["rest"]:
            for n in b["notes"]:
                w[(n["pitch"] - root_pc) % 12] += b["ticks"]
    total = sum(w.values()) or 1
    rel = {k: w[k] / total for k in range(12)}
    third = (3 if rel[3] >= rel[4] else 4) if max(rel[3], rel[4]) >= 0.08 else None
    seventh = 10 if rel[10] >= 0.08 else 11 if rel[11] >= 0.08 else None
    tones = {0, 7} | ({third} if third else {i for i in (3, 4) if i in mode_ivs}) | ({seventh} if seventh else set())
    name = NOTE_NAMES[root_pc] + ("m" if third == 3 else "" if third == 4 else "5") + \
        (("7" if seventh == 10 else "maj7") if third else ("(b7)" if seventh == 10 else "(7M)") if seventh else "")
    return {"deg": deg, "root_pc": root_pc, "third": third, "seventh": seventh, "tones": tones, "name": name,
            "silent": False}


def chord_plan(track, tonic, mode_key):
    ivs = MODES[mode_key][1]
    roots = bar_roots(track, tonic)
    plan, prev = [], None
    for m, deg in zip(track["measures"], roots):
        if deg is None:
            chord = {**prev, "silent": True} if prev else {
                "deg": 0, "root_pc": tonic, "third": None, "seventh": None, "tones": {0, 7}, "name": NOTE_NAMES[tonic] + "5",
                "silent": True}
        else:
            chord = _chord_of(m, (tonic + deg) % 12, deg, ivs)
            prev = chord
        plan.append(chord)
    return plan


def _tone_names(chord):
    return " ".join(NOTE_NAMES[(chord["root_pc"] + i) % 12] for i in sorted(chord["tones"]))


def choose_scale(chord, key, tonic, cfg, run_idx, run_len):
    """Devuelve (raíz, escala, explicación) para un compás."""
    label, ivs, minor = MODES[key][0].lower(), MODES[key][1], key in MINORISH
    tname, cname, d = NOTE_NAMES[tonic], chord["name"], chord["deg"]
    if run_len >= 4 and cfg["static_pent"] and d == 0:
        pent = "blues" if cfg["blues"] and minor else "minor_pentatonic" if minor else "major_pentatonic"
        if run_idx % 2 == 0:
            return tonic, pent, (f"Compases estáticos sobre {cname}: {MODES[pent][0].lower()} de {tname}, "
                                 f"directa y sin choques; en el compás siguiente se abre al modo completo.")
        return tonic, key, (f"Mismo acorde ({cname}) que antes: se abre a {tname} {label} para sumar las notas "
                            f"de color que la pentatónica omitía.")
    if d in ivs:
        if minor and d == 7 and chord["third"] == 4 and cfg["harmonic_v"]:
            return tonic, "harmonic_minor", (f"{cname} es un V mayor en tonalidad menor: su tercera "
                                             f"({NOTE_NAMES[(chord['root_pc'] + 4) % 12]}) es la sensible, "
                                             f"por eso se usa menor armónica de {tname}.")
        if minor and d == 0 and cfg["harmonic_tonic"]:
            return tonic, "harmonic_minor", (f"{cname} es la tónica: menor armónica de {tname} aporta la sensible "
                                             f"y el salto b6→7 típico del estilo neoclásico.")
        return tonic, key, (f"{cname} es el grado {ROMAN[d]} de {tname} {label}: se mantiene el modo y los "
                            f"acentos caen en sus notas ({_tone_names(chord)}).")
    root, rname = chord["root_pc"], NOTE_NAMES[chord["root_pc"]]
    if chord["third"] == 4 and chord["seventh"] == 10:
        return root, "mixolydian", (f"{cname} es dominante y ajeno al modo: mixolidio de {rname} "
                                    f"(su b7 es parte del acorde).")
    if chord["third"] == 4:
        return root, "lydian", (f"{cname} es un acorde mayor ajeno al modo: lidio de {rname}; su #4 "
                                f"evita chocar con la 5ª del acorde.")
    if chord["third"] == 3:
        return root, "dorian", (f"{cname} es un acorde menor ajeno al modo: dórico de {rname} suena "
                                f"menor sin la b6 que choca.")
    return root, "minor_pentatonic", (f"{cname} no tiene tercera y es ajeno al modo: pentatónica menor de "
                                      f"{rname}, la opción más segura.")


def build_plan(track, mode, cfg, start, end):
    sub = {"measures": track["measures"][start - 1:end]}
    chords = chord_plan(sub, mode["root"], mode["scale"])
    run_idx, run_len, i = [0] * len(chords), [1] * len(chords), 0
    while i < len(chords):
        j = i
        while j + 1 < len(chords) and chords[j + 1]["deg"] == chords[i]["deg"] and chords[j + 1]["name"] == chords[i]["name"]:
            j += 1
        for k in range(i, j + 1):
            run_idx[k], run_len[k] = k - i, j - i + 1
        i = j + 1
    plan = []
    for c, ri, rl in zip(chords, run_idx, run_len):
        root, scale, why = choose_scale(c, mode["scale"], mode["root"], cfg, ri, rl)
        plan.append({**c, "scale_root": root, "scale": scale,
                     "scale_label": f"{NOTE_NAMES[root]} {MODES[scale][0].lower()}", "why": why})
    return plan


def _groups(plan, start):
    """Agrupa compases consecutivos con el mismo acorde, escala y razón."""
    out = []
    for i, p in enumerate(plan):
        key = (p["name"], p["scale_label"], p["why"])
        if out and out[-1]["_key"] == key:
            out[-1]["to"] = start + i
        else:
            out.append({"_key": key, "from": start + i, "to": start + i, "chord": p["name"],
                        "scale": p["scale_label"], "why": p["why"]})
    for g in out:
        g.pop("_key")
    return out


def analyze_base(song, track_index, mode_index=0, style="metal", start=1, end=None):
    track = _track(song, track_index)
    ranking = detect_modes(track)
    mode = ranking[max(0, min(mode_index, len(ranking) - 1))]
    n = len(track["measures"])
    end = min(end or n, n)
    plan = build_plan(track, mode, SOLO_STYLES[style], start, end)
    return {
        "tracks": [{"index": i, "name": t["name"], "kind": _kind(t), "bars": len(t["measures"])}
                   for i, t in enumerate(song["tracks"])],
        "mode": mode, "alternatives": ranking, "bars": n, "tempo": song["tempo"],
        "sections": [{"name": s["name"], "start": s["start"] + 1, "length": s["length"]}
                     for s in analyze_structure(track)["sections"]],
        "has_drums": bool(song.get("drums")),
        "chords": [p["name"] for p in plan], "explanations": _groups(plan, start),
    }


# ---------- Generación ----------

def _rhythm(bar_ticks, density, ending=0):
    beats, rest = divmod(bar_ticks, 960)
    out = []
    for _ in range(beats):
        pats, ws = zip(*[(p, w(density)) for p, w in PATTERNS])
        out += random.choices(pats, ws)[0]
    if rest:
        out += [rest // 2] * 2 if rest == 480 and random.random() < 0.5 else [rest]
    i = 0
    while i < len(out) - 1:
        if out[i] == 960 and out[i + 1] == 960 and random.random() < (1 - density) * 0.6:
            out[i:i + 2] = [1920]
        i += 1
    if ending and ending < bar_ticks:
        taken = 0
        while out and taken < ending:
            taken += out.pop()
        if taken > ending:
            out.append(taken - ending)
        out.append(ending)
    return out


def _pool(scale_root, scale, tuning, center):
    pcs = {(scale_root + i) % 12 for i in MODES[scale][1]}
    lo, hi = max(tuning[-1], center - 6), min(tuning[0] + MAX_FRET, center + 8)
    return [p for p in range(lo, hi + 1) if p % 12 in pcs], pcs


def _pitches(pool, tone_pcs, rhythm, steps, start, next_pcs, arp, cfg):
    near = lambda p, cands: min(cands, key=lambda i: abs(pool[i] - p))  # noqa: E731
    tone_idx = [i for i, p in enumerate(pool) if p % 12 in tone_pcs] or list(range(len(pool)))
    cur = near(start, tone_idx)
    idxs, pos = [cur], rhythm[0]
    direction, a = random.choice([1, -1]), tone_idx.index(cur)
    for k, t in enumerate(rhythm[1:], 1):
        if arp:
            a += direction * random.choice([1, 1, 2])
            if not 0 <= a < len(tone_idx):
                direction = -direction
                a = max(0, min(len(tone_idx) - 1, a + 2 * direction))
            cur = tone_idx[a]
        else:
            cur = max(0, min(len(pool) - 1, cur + steps[(k - 1) % len(steps)]))
            if pos % 960 == 0 and random.random() < 0.85:
                n = near(pool[cur], tone_idx)
                if abs(n - cur) <= 2:
                    cur = n
        idxs.append(cur)
        pos += t
    if next_pcs and rhythm[-1] >= 480:
        cands = [i for i, p in enumerate(pool) if p % 12 in next_pcs]
        if cands:
            n = near(pool[idxs[-1]], cands)
            if abs(n - idxs[-1]) <= 2:
                idxs[-1] = n
    pitches = [pool[i] for i in idxs]
    pos = 0
    for k in range(len(rhythm) - 1):  # nota de aproximación cromática antes de un tiempo fuerte
        pos += rhythm[k]
        if rhythm[k] <= 240 and pos % 960 == 0 and random.random() < cfg["approach"]:
            for cand in (pitches[k + 1] - 1, pitches[k + 1] + 1):
                if cand % 12 not in {p % 12 for p in pool} and cand >= pool[0] - 2:
                    pitches[k] = cand
                    break
    return pitches


def _fret(pitches, rhythm, tuning, last, rest_first):
    beats = []
    for k, (p, t) in enumerate(zip(pitches, rhythm)):
        if k == 0 and rest_first:
            beats.append({"rest": True, "ticks": t, "notes": []})
            continue
        s, f = _to_fret(p, tuning, last, MAX_FRET)
        last = (s, f if f else (last[1] if last else 5))
        beats.append({"rest": False, "ticks": t, "notes": [{"string": s, "fret": f, "pitch": p, "tech": []}]})
    return beats, last


def _span(beats):
    frets = [b["notes"][0]["fret"] for b in beats if not b["rest"] and b["notes"][0]["fret"] > 0]
    return max(frets) - min(frets) if frets else 0


def _techniques(beats, pcs, cfg):
    bends = 0
    notes = [b for b in beats if not b["rest"]]
    for b, nxt in zip(notes, notes[1:] + [None]):
        n, t = b["notes"][0], cfg["tech"]
        m = nxt["notes"][0] if nxt else None
        same = m is not None and m["string"] == n["string"] and m["fret"] != n["fret"]
        r = random.random()
        if same and b["ticks"] <= 480 and abs(m["fret"] - n["fret"]) <= 4 and r < t["hammer"]:
            n["tech"].append("hammer")
        elif same and b["ticks"] >= 480 and 2 <= abs(m["fret"] - n["fret"]) <= 7 and r < t["slide"]:
            n["tech"].append("slide")
        elif b["ticks"] >= 480 and n["string"] <= 3 and (n["pitch"] + 2) % 12 in pcs and bends < 2 and r < t["bend"]:
            n["tech"].append("bend")
            bends += 1
        elif b["ticks"] >= 960 and r < t["vibrato"]:
            n["tech"].append("vibrato")
        elif b["ticks"] >= 960 and r < t["vibrato"] + t["harmonic"]:
            n["tech"].append("harmonic")


def generate_solo_bars(plan, bar_ticks_list, tuning, cfg, diff, tonic):
    n = len(plan)
    c0 = min(tuning[-1] + 24, tuning[0] + 5)
    measures, last, prev_pitch, motif = [], None, c0, None
    for i, p in enumerate(plan):
        bar_ticks = bar_ticks_list[i]
        t = i / max(1, n - 1)
        arc = t / 0.75 if t <= 0.75 else 1 - (t - 0.75) / 0.25 * 0.5
        density = max(0.2, min(1.0, cfg["density"] * diff["density"] * (0.7 + 0.6 * arc)))
        pool, pcs = _pool(p["scale_root"], p["scale"], tuning, c0 + round(9 * arc))
        tone_pcs = {(p["root_pc"] + k) % 12 for k in p["tones"]}
        nxt = plan[i + 1] if i + 1 < n else None
        next_pcs = {(nxt["root_pc"] + k) % 12 for k in nxt["tones"]} if nxt else {p["scale_root"] % 12}
        k, remaining = i % 4, n - i
        final = i == n - 1
        ending = 1920 if final and bar_ticks >= 3840 else 960 if (k == 3 or final) and bar_ticks >= 1920 else 0
        kind = "state" if k == 0 or motif is None else (
            random.choice(["same", "invert", "seq"]) if k == 1 else
            random.choice(["rhythm", "arp"]) if k == 2 else "same")
        if kind == "arp" or (kind == "state" and random.random() < cfg["arp"] and not final):
            kind = "arp"
        best = None
        for attempt in range(14):
            fresh = kind == "state" or attempt > 4 or motif is None
            rhythm = motif["rhythm"] if kind in ("same", "invert", "seq") and not fresh and not ending else \
                _rhythm(bar_ticks, density, ending)
            if fresh or kind == "rhythm":
                steps = random.choices(STEP_CHOICES, cfg["steps"], k=max(1, len(rhythm) - 1))
            else:
                steps = [-s for s in motif["steps"]] if kind == "invert" else list(motif["steps"])
            start = prev_pitch + (random.choice([-2, 2]) if kind == "seq" else 0)
            pitches = _pitches(pool, tone_pcs, rhythm, steps, start, next_pcs, kind == "arp", cfg)
            if final:  # el solo termina sobre la raíz del último acorde
                roots = [q for q in pool if q % 12 == p["root_pc"] % 12]
                if roots:
                    pitches[-1] = min(roots, key=lambda q: abs(q - pitches[-1]))
            rest_first = k == 1 and rhythm[0] <= 480 and random.random() < cfg["rest"]
            beats, new_last = _fret(pitches, rhythm, tuning, last, rest_first)
            span = _span(beats)
            if best is None or span < best[0]:
                best = (span, beats, new_last, rhythm, steps, pitches)
            if span <= diff["span"]:
                break
        _, beats, last, rhythm, steps, pitches = best
        if kind in ("state", "rhythm") or motif is None:
            motif = {"rhythm": rhythm, "steps": steps}
        prev_pitch = next((q for q in reversed(pitches)), prev_pitch)
        _techniques(beats, pcs, cfg)
        measures.append({"label": p["name"], "chord": p["name"], "scale": p["scale_label"], "explain": p["why"],
                         "beats": beats, **_bar_degrees(beats, tuning[-1] + ((tonic - tuning[-1]) % 12), p["scale"])})
    return measures


# ---------- Puntuación ----------

def score_solo(measures, plan, diff):
    strong = on_tone = 0
    intervals, ticks, techs, sigs = set(), set(), set(), Counter()
    peaks, spans = [], []
    prev = None
    for m, p in zip(measures, plan):
        pos, sig, top = 0, [], 0
        tones = {(p["root_pc"] + k) % 12 for k in p["tones"]}
        for b in m["beats"]:
            if not b["rest"]:
                n = b["notes"][0]
                ticks.add(b["ticks"])
                techs.update(n["tech"])
                top = max(top, n["pitch"])
                if pos % 960 == 0:
                    strong += 1
                    on_tone += n["pitch"] % 12 in tones
                if prev is not None:
                    intervals.add(min(7, abs(n["pitch"] - prev)))
                    sig.append(n["pitch"] - prev)
                prev = n["pitch"]
            pos += b["ticks"]
        sigs[tuple(sig)] += 1
        peaks.append(top)
        spans.append(_span(m["beats"]))
    repeat = sum(c - 1 for c in sigs.values()) / max(1, len(measures))
    peak_at = peaks.index(max(peaks)) / max(1, len(peaks) - 1)
    ok = sum(s <= diff["span"] for s in spans) / len(spans)

    def ramp(x, lo, hi):
        return min(1.0, max(0.0, (x - lo) / (hi - lo)))

    parts = [
        ("notas de acorde", 20, ramp(on_tone / max(1, strong), 0.4, 0.8), f"{round(100 * on_tone / max(1, strong))}% de los tiempos fuertes cae en nota de acorde (ideal 80%)"),
        ("variedad melódica", 15, ramp(len(intervals), 2, 6), f"{len(intervals)} tamaños de intervalo distintos (ideal 6+)"),
        ("variedad rítmica", 10, ramp(len(ticks), 1, 4), f"{len(ticks)} duraciones distintas (ideal 4+)"),
        ("técnicas", 15, ramp(len(techs), 0, 4), f"{len(techs)} técnicas ({', '.join(sorted(techs)) or 'ninguna'})"),
        ("motivos", 10, 1.0 if 0.2 <= repeat <= 0.6 else ramp(repeat, 0, 0.2) if repeat < 0.2 else ramp(0.9 - repeat, 0, 0.3), f"{round(repeat * 100)}% de compases repiten un contorno (ideal 20-60%)"),
        ("tocabilidad", 20, ramp(ok, 0.6, 1.0), f"{round(ok * 100)}% de compases caben en {diff['span']} trastes"),
        ("clímax", 10, 1.0 if 0.45 <= peak_at <= 0.9 else 0.4, f"la nota más aguda aparece al {round(peak_at * 100)}% del solo (ideal 50-90%)"),
    ]
    details = [{"name": n, "score": round(s * w), "max": w, "hint": h} for n, w, s, h in parts]
    return {"score": sum(d["score"] for d in details), "details": details, "label": "Calidad del solo"}


# ---------- Resultado ----------

def _backing(song, start, end):
    total = len(song["tracks"][0]["measures"])
    out = []
    for t in list(song["tracks"]) + list(song.get("drums", [])):
        ms = t["measures"]
        if len(ms) != total:
            continue
        drums = _kind(t) == "drums"
        out.append({"name": t["name"], "kind": _kind(t), "tuning": t["tuning"], "instrument": t.get("instrument"),
                    "measures": [{"time": m["time_sig"], "beats": [
                        {"rest": b["rest"], "ticks": b["ticks"],
                         "notes": [{"string": n["string"], "fret": n["fret"], "tech": n["tech"],
                                    "pitch": n["fret"] if drums else t["tuning"][n["string"] - 1] + n["fret"]}
                                   for n in b["notes"]]}
                        for b in m["beats"]]} for m in ms[start - 1:end]]})
    return out


def generate_solo_idea(song, track_index, start=1, end=None, mode_index=0, style="metal", difficulty="medium",
                       candidates=6, tempo=None, with_backing=True):
    track = _track(song, track_index)
    n = len(track["measures"])
    end = min(end or n, n)
    if not 1 <= start <= end:
        raise ValueError("Rango de compases inválido")
    if end - start + 1 > MAX_SOLO_BARS:
        raise ValueError(f"Máximo {MAX_SOLO_BARS} compases por solo")
    cfg, diff = SOLO_STYLES[style], DIFFICULTY[difficulty]
    ranking = detect_modes(track)
    mode = ranking[max(0, min(mode_index, len(ranking) - 1))]
    plan = build_plan(track, mode, cfg, start, end)
    tuning = list(track["tuning"] if len(track["tuning"]) >= 6 else STANDARD)
    bars = track["measures"][start - 1:end]
    bar_ticks = [sum(b["ticks"] for b in m["beats"]) or 3840 for m in bars]

    best = None
    for _ in range(max(1, candidates)):
        measures = generate_solo_bars(plan, bar_ticks, tuning, cfg, diff, mode["root"])
        scored = score_solo(measures, plan, diff)
        if best is None or scored["score"] > best[1]["score"]:
            best = (measures, scored)
    measures, scored = best
    for m, src in zip(measures, bars):
        m["time"] = src["time_sig"]

    solo_track = {"name": "Solo (nuevo)", "kind": "guitar", "tuning": tuning, "measures": [
        {"time": m["time"], "beats": m["beats"]} for m in measures]}
    backing = _backing(song, start, end) if with_backing else []
    sections = [{"name": s["name"], "start": max(1, s["start"] + 1 - start + 1),
                 "length": min(s["length"], end - (s["start"] + 1) + 1)}
                for s in analyze_structure(track)["sections"] if start <= s["start"] + 1 <= end]
    return {
        "tempo": int(tempo or song["tempo"]), "key": f"{mode['root_name']} {mode['scale']}", "tuning": tuning,
        "structure": f"Solo de {len(measures)} compases ({SOLO_STYLES[style]['label']}) sobre {mode['root_name']} {mode['label'].lower()}",
        "measures": measures, "tab": render_tab(measures, tuning), "scale_bars": [], "sections": sections,
        "tracks": backing + [solo_track], "thrashness": scored,
        "explanations": _groups(plan, 1),
        "backing": [t["name"] for t in backing],
    }
