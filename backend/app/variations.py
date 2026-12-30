"""Variaciones de un riff: invertir, transponer, cambiar el ritmo, aumentar/disminuir y modular."""
import random
from typing import Literal

from .analyzer import NOTE_NAMES
from .generator import _bar_degrees, _to_fret, render_tab
from .reverse import MODES, detect_modes
from .styles import STANDARD, THRASH_RHYTHMS

BAR = 3840
Kind = Literal["invert", "transpose", "rhythm", "augment", "diminish", "modulate"]


def _key_of(idea: dict, measures) -> tuple[int, str]:
    root_name, _, scale = str(idea.get("key", "")).partition(" ")
    if root_name in NOTE_NAMES and scale in MODES:
        return NOTE_NAMES.index(root_name), scale
    guess = detect_modes({"measures": measures})[0]
    return guess["root"], guess["scale"]


def _remap(measures, tuning, fn):
    """Reemplaza el pitch de cada nota con fn(pitch) y recalcula cuerda/traste."""
    out, last = [], None
    for m in measures:
        beats = []
        for b in m["beats"]:
            notes, used = [], set()
            for n in sorted(b["notes"], key=lambda n: n["pitch"]):
                p = fn(n["pitch"])
                s, f = _to_fret(p, tuning, last)
                if s in used:
                    continue  # dos notas no caben en la misma cuerda
                used.add(s)
                last = (s, f)
                notes.append({**n, "string": s, "fret": f, "pitch": p})
            beats.append({**b, "notes": notes} if notes or b["rest"] else {**b, "rest": True, "notes": []})
        out.append({**m, "beats": beats})
    return out


def _fit_low(pitches, shift_fn, tuning):
    """Sube octavas hasta que ninguna nota quede por debajo de la cuerda más grave."""
    low = min(shift_fn(p) for p in pitches)
    return 12 * max(0, -((low - tuning[-1]) // 12)) if low < tuning[-1] else 0


def _regroup(beats, factor):
    """Escala duraciones y reparte los golpes en compases de 4/4."""
    out, cur, used = [], [], 0
    for b in beats:
        left = round(b["ticks"] * factor)
        while left > 0:
            take = min(left, BAR - used)
            cur.append({**b, "ticks": take})
            used += take
            left -= take
            if used == BAR:
                out.append(cur)
                cur, used = [], 0
    if cur:
        cur.append({"rest": True, "ticks": BAR - used, "notes": []})
        out.append(cur)
    return out


def make_variation(idea: dict, kind: Kind, start: int, end: int, amount: int = 0, target: str | None = None) -> dict:
    measures = idea["measures"][start - 1:end]
    tuning = list(idea["tuning"] or STANDARD)
    root_pc, scale = _key_of(idea, measures)
    pitches = [n["pitch"] for m in measures for b in m["beats"] for n in b["notes"]]
    if not pitches:
        raise ValueError("La selección no tiene notas")
    label = kind

    if kind == "transpose":
        shift = amount or 0
        if min(pitches) + shift < tuning[-1] or max(pitches) + shift > tuning[0] + 20:
            raise ValueError("La transposición sale del rango de la guitarra")
        new = _remap(measures, tuning, lambda p: p + shift)
        root_pc = (root_pc + shift) % 12
        label = f"transpuesta {shift:+d}"
    elif kind == "invert":
        pivot = [n["pitch"] for b in measures[0]["beats"] for n in b["notes"]][0]
        lift = _fit_low(pitches, lambda p: 2 * pivot - p, tuning)
        new = _remap(measures, tuning, lambda p: 2 * pivot - p + lift)
        label = "invertida"
    elif kind == "modulate":
        if target not in MODES:
            raise ValueError("Elige el modo de destino")
        src, dst = MODES[scale][1], MODES[target][1]
        base = root_pc

        def mod(p):
            rel = (p - base) % 12
            idx = max((i for i, iv in enumerate(src) if iv <= rel), default=0)
            extra = rel - src[idx]  # nota cromática: conserva su distancia al grado inferior
            return p - rel + dst[min(idx, len(dst) - 1)] + extra

        lift = _fit_low(pitches, mod, tuning)
        new = _remap(measures, tuning, lambda p: mod(p) + lift)
        scale, label = target, f"modulada a {MODES[target][0].lower()}"
    elif kind == "rhythm":
        new = []
        seq = [n for m in measures for b in m["beats"] if not b["rest"] and b["notes"] for n in [b["notes"]]]
        i = 0
        for m in measures:
            rhythm = random.choice(THRASH_RHYTHMS)
            beats = []
            for t in rhythm:
                if t < 0 or not seq:
                    beats.append({"rest": True, "ticks": abs(t), "notes": []})
                    continue
                notes = [{**n} for n in seq[i % len(seq)]]
                i += 1
                beats.append({"rest": False, "ticks": t, "notes": notes})
            new.append({**m, "beats": beats})
        label = "otro ritmo"
    elif kind in ("augment", "diminish"):
        flat = [b for m in measures for b in m["beats"]]
        bars = _regroup(flat, 2 if kind == "augment" else 0.5)
        new = [{"label": measures[0].get("label", "A"), "beats": b} for b in bars]
        label = "aumentada" if kind == "augment" else "disminuida"
    else:
        raise ValueError("Variación desconocida")

    low = tuning[-1]
    tonic = low + ((root_pc - low) % 12)
    for m in new:
        m.update(_bar_degrees(m["beats"], tonic, scale))
    out = {k: v for k, v in idea.items() if k not in ("tracks", "sections", "thrashness")}
    out.update({"measures": new, "key": f"{NOTE_NAMES[root_pc]} {scale}", "structure": f"variación {label}",
                "scale_bars": [k for k, m in enumerate(new, 1) if m.get("characteristic")],
                "tab": render_tab(new, tuning)})
    return out
