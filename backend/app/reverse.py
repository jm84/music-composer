"""Ingeniería inversa: modo/escala, armonía y recursos compositivos de una pista."""
from collections import Counter

from .analyzer import NOTE_NAMES

MODES = {
    "major": ("Mayor (jónico)", [0, 2, 4, 5, 7, 9, 11]),
    "dorian": ("Dórico", [0, 2, 3, 5, 7, 9, 10]),
    "phrygian": ("Frigio", [0, 1, 3, 5, 7, 8, 10]),
    "lydian": ("Lidio", [0, 2, 4, 6, 7, 9, 11]),
    "mixolydian": ("Mixolidio", [0, 2, 4, 5, 7, 9, 10]),
    "minor": ("Menor natural (eolio)", [0, 2, 3, 5, 7, 8, 10]),
    "locrian": ("Locrio", [0, 1, 3, 5, 6, 8, 10]),
    "harmonic_minor": ("Menor armónica", [0, 2, 3, 5, 7, 8, 11]),
    "melodic_minor": ("Menor melódica", [0, 2, 3, 5, 7, 9, 11]),
    "phrygian_dominant": ("Frigio dominante", [0, 1, 4, 5, 7, 8, 10]),
    "minor_pentatonic": ("Pentatónica menor", [0, 3, 5, 7, 10]),
    "major_pentatonic": ("Pentatónica mayor", [0, 2, 4, 7, 9]),
    "blues": ("Blues", [0, 3, 5, 6, 7, 10]),
}
DEGREE_NAMES = ["1", "b2", "2", "b3", "3", "4", "b5", "5", "b6", "6", "b7", "7"]
ROMAN = ["I", "bII", "II", "bIII", "III", "IV", "bV", "V", "bVI", "VI", "bVII", "VII"]
MINORISH = {"minor", "phrygian", "locrian", "harmonic_minor", "dorian", "melodic_minor",
            "minor_pentatonic", "blues", "phrygian_dominant"}
GALLOP = (480, 240, 240)


def _pitch_class_weights(track):
    """Peso por clase de altura (por duración), graves y última nota de cada compás."""
    weights, bass, firsts = Counter(), Counter(), Counter()
    for m in track["measures"]:
        last_pc = None
        for b in m["beats"]:
            if b["rest"] or not b["notes"]:
                continue
            for n in b["notes"]:
                weights[n["pitch"] % 12] += b["ticks"]
            low = min(n["pitch"] for n in b["notes"]) % 12
            bass[low] += b["ticks"]
            if last_pc is None:
                last_pc = low
        if last_pc is not None:
            firsts[last_pc] += 1
    return weights, bass, firsts


def detect_modes(track, top=3):
    """Ranking de (tónica, modo). Los modos relativos comparten notas: desempata la tónica."""
    weights, bass, firsts = _pitch_class_weights(track)
    total = sum(weights.values()) or 1
    bass_total = sum(bass.values()) or 1
    first_total = sum(firsts.values()) or 1
    ranked = []
    for root in range(12):
        for key, (label, ivs) in MODES.items():
            inside = sum(weights[(root + i) % 12] for i in ivs) / total
            tonic = 0.5 * bass[root] / bass_total + 0.3 * weights[root] / total + 0.2 * firsts[root] / first_total
            # en pentatónicas y blues las notas de más son comunes: se penalizan menos
            score = inside + 0.6 * tonic - 0.015 * len(ivs)
            ranked.append((score, root, key, label, inside))
    ranked.sort(reverse=True)
    out = []
    for score, root, key, label, inside in ranked[:top]:
        out.append({"root": root, "root_name": NOTE_NAMES[root], "scale": key, "label": label,
                    "coverage": round(inside, 3), "score": round(score, 3)})
    return out


def degree_usage(track, root, scale):
    weights, _, _ = _pitch_class_weights(track)
    total = sum(weights.values()) or 1
    ivs = set(MODES[scale][1])
    usage = {DEGREE_NAMES[d]: round(weights[(root + d) % 12] / total, 3) for d in range(12)}
    outside = round(sum(weights[(root + d) % 12] for d in range(12) if d not in ivs) / total, 3)
    return {"by_degree": usage, "outside_scale": outside}


def bar_roots(track, root):
    """Grado (0-11) del bajo dominante de cada compás, o None si es silencio."""
    out = []
    for m in track["measures"]:
        acc = Counter()
        for b in m["beats"]:
            if b["rest"] or not b["notes"]:
                continue
            acc[min(n["pitch"] for n in b["notes"]) % 12] += b["ticks"]
        out.append((acc.most_common(1)[0][0] - root) % 12 if acc else None)
    return out


def harmony(track, root, scale):
    minor = scale in MINORISH
    names = [None if d is None else (ROMAN[d].lower() if minor and d in (0, 5, 7) else ROMAN[d])
             for d in bar_roots(track, root)]
    seq = [n for n in names if n]
    compact = [x for i, x in enumerate(seq) if i == 0 or x != seq[i - 1]]
    moves = Counter(f"{a} → {b}" for a, b in zip(compact, compact[1:]))
    # progresión repetida más frecuente (ciclos de 2 a 8 acordes sobre la secuencia compacta)
    best = None
    for n in range(2, 9):
        grams = Counter(tuple(compact[i:i + n]) for i in range(len(compact) - n + 1))
        for g, c in grams.items():
            if c >= 2 and len(set(g)) > 1 and (best is None or c * n > best[1] * len(best[0])):
                best = (g, c)
    return {
        "progression": " – ".join(compact[:24]),
        "loop": {"chords": " – ".join(best[0]), "times": best[1]} if best else None,
        "moves": [[k, v] for k, v in moves.most_common(6)],
        "distinct": sorted(set(compact), key=compact.index),
    }


def _runs(track):
    """Recorre las notas agudas de cada acorde como línea melódica."""
    line = []
    for m in track["measures"]:
        for b in m["beats"]:
            if not b["rest"] and b["notes"]:
                line.append((max(n["pitch"] for n in b["notes"]), b))
    return line


def resources(track, root, scale):
    """Lista de recursos detectados; `lesson` enlaza con la sección de teoría."""
    found = []
    beats = [b for m in track["measures"] for b in m["beats"] if not b["rest"] and b["notes"]]
    n_notes = sum(len(b["notes"]) for b in beats) or 1
    n_beats = len(beats) or 1
    techs = Counter(t for b in beats for n in b["notes"] for t in n["tech"])

    def add(rid, name, lesson, evidence):
        found.append({"id": rid, "name": name, "lesson": lesson, "evidence": evidence})

    power = sum(1 for b in beats if len(b["notes"]) >= 2 and
                {n["pitch"] - min(x["pitch"] for x in b["notes"]) for n in b["notes"]} <= {0, 7, 12})
    if power / n_beats > 0.15:
        add("power_chords", "Power chords (quintas)", "power-chords", f"{round(100 * power / n_beats)}% de los golpes")
    if techs["palm_mute"] / n_notes > 0.2:
        add("palm_mute", "Palm mute", "palm-mute", f"{round(100 * techs['palm_mute'] / n_notes)}% de las notas")
    for tech, rid, name, lesson in (("bend", "bends", "Bends", "expresion"), ("vibrato", "vibrato", "Vibrato", "expresion"),
                                    ("slide", "slides", "Slides", "legato"), ("hammer", "legato", "Legato (hammer/pull)", "legato"),
                                    ("harmonic", "harmonics", "Armónicos", "armonicos")):
        if techs[tech] / n_notes > 0.03:
            add(rid, name, lesson, f"{round(100 * techs[tech] / n_notes)}% de las notas")

    # nota pedal: la misma nota grave repetida muchas veces seguidas
    lows = [min(n["pitch"] for n in b["notes"]) for b in beats]
    longest = cur = 1
    for a, b in zip(lows, lows[1:]):
        cur = cur + 1 if a == b else 1
        longest = max(longest, cur)
    if longest >= 8:
        add("pedal", "Nota pedal / chugging", "pedal", f"hasta {longest} golpes seguidos sobre la misma nota")

    ticks = [b["ticks"] for b in beats]
    gallops = sum(1 for i in range(len(ticks) - 2) if tuple(ticks[i:i + 3]) == GALLOP)
    if gallops >= 4:
        add("gallop", "Galope (corchea + 2 semicorcheas)", "ritmo", f"{gallops} apariciones")
    if sum(1 for t in ticks if t <= 240) / n_beats > 0.4:
        add("fast_subdivision", "Subdivisión rápida (semicorcheas)", "ritmo",
            f"{round(100 * sum(1 for t in ticks if t <= 240) / n_beats)}% de los golpes")

    line = _runs(track)
    pitches = [p for p, _ in line]
    tritone = sum(1 for a, b in zip(pitches, pitches[1:]) if abs(a - b) % 12 == 6)
    if tritone >= 3:
        add("tritone", "Trítono (intervalo diabólico)", "tritono", f"{tritone} saltos de 6 semitonos")
    chrom = steps = 0
    for a, b in zip(pitches, pitches[1:]):
        steps = steps + 1 if abs(a - b) == 1 else 0
        if steps == 2:
            chrom += 1
    if chrom >= 3:
        add("chromatic", "Líneas cromáticas", "cromatismo", f"{chrom} pasajes de 3+ semitonos seguidos")

    weights, _, _ = _pitch_class_weights(track)
    total = sum(weights.values()) or 1
    if scale in ("phrygian", "phrygian_dominant", "locrian") and weights[(root + 1) % 12] / total > 0.03:
        add("flat2", "b2 característica", "frigio", f"{round(100 * weights[(root + 1) % 12] / total)}% del material")
    if scale == "harmonic_minor" or (scale in MINORISH and weights[(root + 11) % 12] / total > 0.03):
        add("leading_tone", "Sensible sobre menor (7 natural)", "menor-armonica",
            f"{round(100 * weights[(root + 11) % 12] / total)}% del material")
    if any(len(b["notes"]) >= 2 and max(n["pitch"] for n in b["notes"]) - min(n["pitch"] for n in b["notes"]) == 12
           for b in beats):
        add("octaves", "Octavas", "power-chords", "dobla melodías o acordes a la octava")

    sigs = Counter(tuple(m["time_sig"]) for m in track["measures"])
    odd = [f"{a}/{b}" for (a, b), _ in sigs.items() if (a, b) != (4, 4)]
    if odd:
        add("odd_meter", "Compases no 4/4", "compas", ", ".join(odd))
    return found


def summarize(mode, harm, res, tempo=None):
    """Resumen en lenguaje natural de lo que se infiere de la pista."""
    parts = [f"Suena en {mode['root_name']} {mode['label'].lower()} (cubre el {round(mode['coverage'] * 100)}% de las notas)."]
    if harm["loop"]:
        parts.append(f"Se apoya en el ciclo armónico {harm['loop']['chords']} (×{harm['loop']['times']}).")
    elif harm["progression"]:
        parts.append(f"Movimiento de graves: {harm['progression']}.")
    if res:
        parts.append("Recursos: " + ", ".join(r["name"].lower() for r in res) + ".")
    return " ".join(parts)


def reverse_engineer(track, tempo=None) -> dict:
    ranking = detect_modes(track)
    best = ranking[0]
    harm = harmony(track, best["root"], best["scale"])
    res = resources(track, best["root"], best["scale"])
    return {
        "mode": best,
        "alternatives": ranking[1:],
        "degrees": degree_usage(track, best["root"], best["scale"]),
        "harmony": harm,
        "resources": res,
        "summary": summarize(best, harm, res, tempo),
    }
