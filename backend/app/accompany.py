"""Acompañamiento (batería y bajo) para una idea guardada o recién generada."""
import copy

from .analyzer import SCALES
from .rhythm_section import BASS_TUNING, METER_PATTERNS, PATTERNS, bass_bars, drum_bar

GUITAR_NAME, BASS_NAME, DRUMS_NAME, VOICE_NAME = "Guitarra rítmica", "Bajo", "Batería", "Voz"

DRUM_STYLES = {
    "thrash": "Thrash (bombo en 1 y 3, caja en 2 y 4)",
    "skank": "Skank (hi-hat a contratiempo)",
    "double": "Doble bombo continuo",
    "half": "Medio tiempo (pesado y lento)",
    "blast": "Blast beat (muy rápido)",
    "breakdown": "Breakdown (golpes espaciados)",
    "dbeat": "D-beat (punk / crust)",
}
BASS_STYLES = {
    "double": "Dobla la guitarra una octava abajo",
    "pick16": "Púa rápida en semicorcheas",
    "root": "Notas largas sobre la raíz",
}
assert set(DRUM_STYLES) - {"dbeat"} <= set(PATTERNS)


def bar_ticks(measure) -> int:
    return sum(b["ticks"] for b in measure["beats"])


def time_of(measure):
    if measure.get("time"):
        return tuple(measure["time"])
    t = bar_ticks(measure)
    if t % 960 == 0:
        return (t // 960, 4)
    return (t // 480, 8) if t % 480 == 0 else (4, 4)


def ensure_tracks(idea: dict) -> list:
    """Pistas de la idea; una idea de solo guitarra se envuelve como 'Guitarra rítmica'."""
    if idea.get("tracks"):
        return copy.deepcopy(idea["tracks"])
    return [{"name": GUITAR_NAME, "kind": "guitar", "tuning": list(idea["tuning"]),
             "measures": [{"time": list(time_of(m)), "beats": copy.deepcopy(m["beats"])} for m in idea["measures"]]}]


def guitar_bars(idea: dict) -> list:
    """Compases de la primera guitarra con notas: la que marca la armonía."""
    for t in idea.get("tracks") or []:
        if t.get("kind", "guitar") == "guitar" and any(not b["rest"] for m in t["measures"] for b in m["beats"]):
            return t["measures"]
    return idea["measures"]


def scale_of(idea: dict) -> str:
    scale = str(idea.get("key", "")).partition(" ")[2]
    return scale if scale in SCALES else "minor"


def add_rhythm_section(idea: dict, pattern="thrash", with_bass=True, fills=True, bass_style="double") -> dict:
    if pattern not in DRUM_STYLES or bass_style not in BASS_STYLES:
        raise ValueError("Estilo de batería o bajo desconocido")
    bars = guitar_bars(idea)
    n = len(bars)
    times = [time_of(m) for m in bars]
    beats = [m["beats"] for m in bars]
    all_pitches = [x["pitch"] for bs in beats for b in bs if not b["rest"] for x in b["notes"] if "pitch" in x]
    global_low = min(all_pitches) if all_pitches else BASS_TUNING[-1] + 12

    specs, plans = [], []
    for i, (t, bs) in enumerate(zip(times, beats)):
        spec = {"pattern": pattern}
        if t != (4, 4) and t not in METER_PATTERNS:
            spec["silent"] = True  # compás sin patrón de batería definido
        if i == 0:
            spec["crash"] = True
        fill_here = fills and (i + 1) % 4 == 0
        if fill_here:
            spec["fill"] = "riff"
        specs.append(spec)
        low = [x["pitch"] for b in bs if not b["rest"] for x in b["notes"] if "pitch" in x]
        plans.append({"mode": bass_style, "pitch": min(low) if low else global_low, "fill": fill_here})

    out = copy.deepcopy(idea)
    tracks = ensure_tracks(idea)
    drop = {"drums", "bass"} if with_bass else {"drums"}
    tracks = [t for t in tracks if t.get("kind") not in drop]
    if with_bass:
        bass = bass_bars(beats, plans, times, scale_of(idea))
        tracks.append({"name": BASS_NAME, "kind": "bass", "tuning": BASS_TUNING,
                       "measures": [{**m, "time": list(t)} for m, t in zip(bass, times)]})
    tracks.append({"name": DRUMS_NAME, "kind": "drums", "tuning": [0] * 6,
                   "measures": [{**drum_bar(t, s, bs), "time": list(t)} for t, s, bs in zip(times, specs, beats)]})
    out["tracks"] = tracks
    return out
