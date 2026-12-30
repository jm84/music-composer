"""Análisis de estructura y recursos compositivos de una canción parseada."""
from collections import Counter

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "minor_pentatonic": [0, 3, 5, 7, 10],
    "locrian": [0, 1, 3, 5, 6, 8, 10],
}
DURATION_NAMES = {3840: "whole", 1920: "half", 960: "quarter", 480: "eighth", 240: "16th", 120: "32nd"}
CHORD_SHAPES = {
    (0, 7): "power", (0, 7, 12): "power", (0, 3, 7): "min", (0, 4, 7): "maj",
    (0, 3, 6): "dim", (0, 3, 7, 10): "min7", (0, 4, 7, 10): "dom7", (0, 5, 7): "sus4",
}


def pitched_beats(track):
    for m in track["measures"]:
        for b in m["beats"]:
            if not b["rest"]:
                yield b


def detect_scale(pitches: Counter) -> dict:
    """Elige (raíz, escala) que cubre mejor el histograma de alturas, penalizando notas fuera."""
    pc = Counter()
    for p, c in pitches.items():
        pc[p % 12] += c
    total = sum(pc.values()) or 1
    best = None
    for root in range(12):
        for name, ivs in SCALES.items():
            inside = sum(pc[(root + i) % 12] for i in ivs)
            score = inside / total - 0.02 * len(ivs) + 0.1 * pc[root] / total
            if best is None or score > best[0]:
                best = (score, root, name, inside / total)
    _, root, name, cover = best
    return {"root": root, "root_name": NOTE_NAMES[root], "scale": name, "coverage": round(cover, 3)}


def measure_fingerprint(m) -> tuple:
    return tuple((b["ticks"], tuple(sorted(n["pitch"] for n in b["notes"]))) for b in m["beats"])


def rhythm_fingerprint(m) -> tuple:
    return tuple((b["ticks"], b["rest"]) for b in m["beats"])


MAX_RIFF_BARS = 8
MAX_RIFFS_SHOWN = 15
UNIQUE, SILENCE = -1, -2  # valores especiales en bar_riffs


def detect_riffs(track) -> dict:
    """Agrupa compases en riffs: bloques de 1 a 8 compases que se repiten seguidos."""
    from .generator import render_tab  # import tardío: generator importa este módulo

    measures = track["measures"]
    seen = {}
    fps = [seen.setdefault(measure_fingerprint(m), len(seen)) for m in measures]
    silent = [all(b["rest"] for b in m["beats"]) for m in measures]
    n, segments, i = len(fps), [], 0
    while i < n:
        best_len, best_times = 1, 1
        for length in range(1, MAX_RIFF_BARS + 1):
            block = fps[i:i + length]
            if len(block) < length:
                break
            times = 1
            while fps[i + times * length:i + (times + 1) * length] == block:
                times += 1
            if times >= 2 and length * times > best_len * best_times:
                best_len, best_times = length, times
        segments.append((i, best_len, best_times))
        i += best_len * best_times

    occurrences, first = Counter(), {}
    for start, length, times in segments:
        if all(silent[start:start + length]):
            continue
        key = tuple(fps[start:start + length])
        occurrences[key] += times
        first.setdefault(key, start)
    ranked = [k for k, c in sorted(occurrences.items(), key=lambda kc: -kc[1] * len(kc[0]))
              if c >= 2][:MAX_RIFFS_SHOWN]
    index = {k: r for r, k in enumerate(ranked)}
    riffs = [{"name": f"Riff {r + 1}", "bars": len(k), "times": occurrences[k], "first_bar": first[k] + 1,
              "tab": render_tab(measures[first[k]:first[k] + len(k)], track["tuning"])}
             for r, k in enumerate(ranked)]

    bar_riffs, outline = [], []
    for start, length, times in segments:
        if all(silent[start:start + length]):
            kind, text = SILENCE, f"silencio ({length * times} comp.)"
        else:
            kind = index.get(tuple(fps[start:start + length]), UNIQUE)
            text = f"Riff {kind + 1}" + (f" ×{times}" if times > 1 else "") if kind >= 0 else None
        bar_riffs += [kind] * (length * times)
        if kind == UNIQUE:  # los compases sin repetir se juntan en un solo tramo
            if outline and outline[-1][0] == UNIQUE:
                outline[-1][1] += length * times
            else:
                outline.append([UNIQUE, length * times])
        else:
            outline.append([kind, text])
    return {
        "riffs": riffs,
        "bar_riffs": bar_riffs,
        "outline": " · ".join(f"{o[1]} comp. sin repetir" if o[0] == UNIQUE else o[1] for o in outline),
    }


def analyze_structure(track) -> dict:
    labels, seen = [], {}
    for m in track["measures"]:
        fp = measure_fingerprint(m)
        if fp not in seen:
            seen[fp] = chr(ord("A") + len(seen)) if len(seen) < 26 else f"V{len(seen)}"
        labels.append(seen[fp])
    sections, cur = [], None
    for i, m in enumerate(track["measures"]):
        if m["marker"] or cur is None:
            cur = {"name": m["marker"] or "Intro", "start": i, "length": 0}
            sections.append(cur)
        cur["length"] += 1
    n = len(track["measures"]) or 1
    return {
        "measures": len(track["measures"]),
        "labels": "".join(labels),
        "unique_measures": len(seen),
        "repetition_ratio": round(1 - len(seen) / n, 3),
        "sections": sections,
    }


def analyze_track(track) -> dict:
    pitches, durations, chords, techs, intervals = Counter(), Counter(), Counter(), Counter(), Counter()
    rests = beats_total = 0
    prev = None
    for m in track["measures"]:
        for b in m["beats"]:
            beats_total += 1
            if b["rest"]:
                rests += 1
                continue
            durations[b["ticks"]] += 1
            ps = sorted(n["pitch"] for n in b["notes"])
            for n in b["notes"]:
                pitches[n["pitch"]] += 1
                techs.update(n["tech"])
            if len(ps) > 1:
                shape = tuple(p - ps[0] for p in ps)
                chords[CHORD_SHAPES.get(shape, "other")] += 1
            lead = ps[0]
            if prev is not None:
                intervals[lead - prev] += 1
            prev = lead
    from .reverse import reverse_engineer  # import tardío: reverse importa este módulo

    key = detect_scale(pitches)
    total_notes = sum(pitches.values()) or 1
    return {
        "reverse": reverse_engineer(track),
        "name": track["name"],
        "tuning": track["tuning"],
        "key": key,
        "pitch_range": [min(pitches), max(pitches)] if pitches else None,
        "rhythm": {DURATION_NAMES.get(k, str(k)): v for k, v in durations.most_common()},
        "rest_ratio": round(rests / (beats_total or 1), 3),
        "chords": dict(chords.most_common()),
        "techniques": {k: round(v / total_notes, 3) for k, v in techs.most_common()},
        "top_intervals": [[k, v] for k, v in intervals.most_common(8)],
        "structure": {**analyze_structure(track), **detect_riffs(track)},
    }


def analyze_song(song: dict) -> dict:
    tracks = [analyze_track(t) for t in song["tracks"] if any(True for _ in pitched_beats(t))]
    time_sigs = Counter(tuple(m["time_sig"]) for t in song["tracks"] for m in t["measures"])
    return {
        "title": song["title"],
        "artist": song["artist"],
        "tempo": song["tempo"],
        "time_signatures": [f"{a}/{b}" for (a, b), _ in time_sigs.most_common()],
        "tracks": tracks,
    }
