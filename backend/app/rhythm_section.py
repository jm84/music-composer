"""Batería y bajo de una canción completa, derivados de la guitarra de cada compás."""
import random

from .analyzer import SCALES
from .generator import _to_fret

SLOT = 240  # una semicorchea
KICK, SNARE, HAT, CRASH = 36, 38, 42, 49
TOMS = [48, 45, 43]
BASS_TUNING = [43, 38, 33, 28]

_EVENS = set(range(0, 16, 2))
# nombre -> (bombo, caja, hi-hat) en semicorcheas 0-15
PATTERNS = {
    "thrash": ({0, 8}, {4, 12}, _EVENS),
    "skank": ({0, 8}, {4, 12}, {2, 6, 10, 14}),  # hi-hat a contratiempo
    "double": (set(range(16)), {4, 12}, _EVENS),  # doble bombo continuo
    "half": ({0, 10}, {8}, {0, 4, 8, 12}),
    "blast": ({0, 4, 8, 12}, {2, 6, 10, 14}, _EVENS),
    "breakdown": ({0, 2, 6, 10}, {8}, {0, 4, 8, 12}),
    "build_q": ({0, 4, 8, 12}, set(), {2, 6, 10, 14}),
    "build_e": ({0, 4, 8, 12}, {4, 12}, _EVENS),
}
DBEATS = [({0, 2, 8, 10}, {4, 12}, _EVENS), ({0, 2, 6, 8, 10, 14}, {4, 12}, _EVENS),
          ({0, 2, 8, 10, 14}, {4, 12}, _EVENS)]
METER_PATTERNS = {
    (3, 4): ({0, 2, 6}, {4, 8}, set(range(0, 12, 2))),
    (6, 8): ({0, 2, 8}, {6}, set(range(0, 12, 2))),
    (7, 8): ({0, 8}, {4, 10}, set(range(0, 14, 2))),
}


def _pattern(time, name):
    if time != (4, 4):
        return METER_PATTERNS[time]
    return random.choice(DBEATS) if name == "dbeat" else PATTERNS[name]


def _onsets(guitar_beats):
    pos = 0
    for b in guitar_beats:
        yield pos // SLOT, b
        pos += b["ticks"]


def drum_bar(time, spec, guitar_beats=None):
    """spec: pattern, silent, cut, fill (riff/roll), crash, ending, accents."""
    time = tuple(time)
    n = time[0] * 3840 // time[1] // SLOT
    slots = [[] for _ in range(n)]
    if not spec.get("silent") and not spec.get("ending"):
        kick, snare, hat = _pattern(time, spec["pattern"])
        for pool, inst in ((kick, KICK), (snare, SNARE), (hat, HAT)):
            for s in pool:
                if s < n:
                    slots[s].append(inst)
        if guitar_beats and spec.get("accents", True):
            crashes = 0  # crash sobre los golpes fuertes de la guitarra (sin palm mute)
            for s, b in _onsets(guitar_beats):
                if s == 0 or s >= n or s % 2 or b["rest"] or b["ticks"] < 480 or crashes >= 2:
                    continue
                if {"palm_mute", "dead"} & set(b["notes"][0]["tech"]):
                    continue
                slots[s] = [m for m in slots[s] if m != HAT] + [CRASH]
                crashes += 1
        fill = spec.get("fill")
        if fill == "roll":
            slots[n - 8:] = [[SNARE] for _ in range(8)]
        elif fill == "riff":
            hits = [s for s, b in _onsets(guitar_beats or []) if s >= n - 4 and not b["rest"]]
            seq = [SNARE] + TOMS
            slots[n - 4:] = [[] for _ in range(4)]
            if len(hits) >= 3:  # el fill sigue el ritmo del riff
                for i, s in enumerate(hits):
                    slots[s] = [seq[i % 4]]
            else:
                slots[n - 4:] = [[m] for m in seq]
        if spec.get("crash"):
            slots[0] = [m for m in slots[0] if m != HAT] + [CRASH]
        for i in range(spec.get("cut", n), n):
            slots[i] = []
    if spec.get("ending"):
        slots[0] = [KICK, CRASH]
    beats = []
    for notes in slots:
        if notes:
            beats.append({"rest": False, "ticks": SLOT, "notes": [
                {"string": k + 1, "fret": m, "pitch": m, "tech": []} for k, m in enumerate(notes)]})
        elif beats and beats[-1]["rest"]:
            beats[-1]["ticks"] += SLOT
        else:
            beats.append({"rest": True, "ticks": SLOT, "notes": []})
    return {"beats": beats}


def _fit(pitch):
    while pitch < BASS_TUNING[-1]:
        pitch += 12
    return pitch


def _bass_spec(beats, plan, ticks, scale):
    """Lista (nota o None, ticks) del compás de bajo según el modo del plan."""
    pitches = [n["pitch"] for b in beats if not b["rest"] for n in b["notes"]]
    if plan["mode"] == "root":
        return [(_fit(plan["pitch"] - 12), ticks)]
    if not pitches:
        return [(None, b["ticks"]) for b in beats]
    low = _fit(min(pitches) - 12)
    if plan["mode"] == "pick16":  # púa rápida en semicorcheas
        spec = [(low, SLOT)] * (ticks // SLOT)
    else:  # dobla la guitarra una octava abajo
        spec = [(None if b["rest"] else _fit(min(n["pitch"] for n in b["notes"]) - 12), b["ticks"])
                for b in beats]
    if plan.get("fill"):
        cut, out, pos = ticks - 960, [], 0
        for p, t in spec:
            if pos >= cut:
                break
            out.append((p, min(t, cut - pos)))
            pos += t
        pool = sorted({low + iv for iv in SCALES[scale]} | {low + 12})
        st = random.randrange(len(pool) - 4)
        run = pool[st:st + 4]
        spec = out + [(p, SLOT) for p in (run if random.random() < 0.5 else run[::-1])]
    return spec


def bass_bars(bars, plans, times, scale):
    out, last = [], None
    for beats, plan, time in zip(bars, plans, times):
        ticks = time[0] * 3840 // time[1]
        out_beats = []
        for pitch, t in _bass_spec(beats, plan, ticks, scale):
            if pitch is None:
                out_beats.append({"rest": True, "ticks": t, "notes": []})
                continue
            s, f = _to_fret(pitch, BASS_TUNING, last)
            last = (s, f if f else (last[1] if last else 3))
            out_beats.append({"rest": False, "ticks": t,
                              "notes": [{"string": s, "fret": f, "pitch": pitch, "tech": []}]})
        out.append({"beats": out_beats})
    return out
