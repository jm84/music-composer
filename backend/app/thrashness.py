"""Puntúa qué tan bien encaja una idea en un estilo (0-100) y elige la mejor entre varias candidatas."""
from collections import Counter

EXPRESSIVE = {"bend", "vibrato", "slide", "hammer"}

# Por estilo: métrica -> (peso, tipo, parámetros, texto de ayuda)
STYLES = {
    "thrash": {
        "label": "Thrash-ness", "scale": "phrygian", "tempo": (180, 230),
        "criteria": {
            "tempo": (15, "band", (160, 240, 120, 280), "BPM (ideal 160-240)"),
            "palm_mute": (20, "band", (0.5, 0.9, 0.1, 1.2), "con palm mute (ideal 50-90%)"),
            "color": (15, "ramp", (0, 0.3), "de compases con b2 o tritono (ideal 30%+)"),
            "drive": (10, "ramp", (0.5, 0.9), "de notas en corcheas o más rápidas (ideal 90%)"),
            "repeticion": (10, "band", (0.4, 0.85, 0.0, 1.0), "de compases repetidos (ideal 40-85%)"),
            "tecnicas": (10, "ramp", (0, 3), "técnicas distintas"),
            "registro": (10, "ramp", (0.6, 0.9), "de notas en el registro grave (ideal 90%)"),
            "ritmo": (10, "ramp", (0, 0.3), "de compases con galope o semicorcheas seguidas (ideal 30%+)"),
        },
    },
    "death": {
        "label": "Death metal", "scale": "phrygian", "tempo": (190, 260),
        "criteria": {
            "tempo": (10, "band", (180, 260, 130, 300), "BPM (ideal 180-260)"),
            "palm_mute": (15, "band", (0.5, 0.95, 0.1, 1.2), "con palm mute (ideal 50-95%)"),
            "color": (20, "ramp", (0, 0.4), "de compases con b2 o tritono (ideal 40%+)"),
            "drive": (10, "ramp", (0.5, 0.9), "de notas en corcheas o más rápidas"),
            "registro": (15, "ramp", (0.7, 0.95), "de notas en el registro grave (ideal 95%)"),
            "tremolo": (10, "ramp", (0, 0.15), "de notas con tremolo picking (ideal 15%+)"),
            "repeticion": (10, "band", (0.3, 0.75, 0.0, 1.0), "de compases repetidos (ideal 30-75%)"),
            "ritmo": (10, "ramp", (0, 0.4), "de compases con galope o semicorcheas seguidas"),
        },
    },
    "heavy": {
        "label": "Heavy metal clásico", "scale": "minor", "tempo": (110, 160),
        "criteria": {
            "tempo": (15, "band", (100, 170, 70, 220), "BPM (ideal 100-170)"),
            "palm_mute": (15, "band", (0.15, 0.55, 0.0, 0.9), "con palm mute (ideal 15-55%)"),
            "acordes": (15, "ramp", (0.1, 0.4), "de golpes con acordes o quintas (ideal 40%+)"),
            "expresivo": (15, "ramp", (0, 0.15), "de notas con bend, vibrato, slide o legato (ideal 15%+)"),
            "repeticion": (10, "band", (0.4, 0.8, 0.0, 1.0), "de compases repetidos (ideal 40-80%)"),
            "registro": (10, "band", (0.4, 0.8, 0.1, 1.0), "de notas en el registro grave (ideal 40-80%)"),
            "tecnicas": (10, "ramp", (0, 4), "técnicas distintas"),
            "ritmo": (10, "ramp", (0, 0.25), "de compases con galope o semicorcheas seguidas"),
        },
    },
    "neoclassical": {
        "label": "Neoclásico", "scale": "harmonic_minor", "tempo": (130, 180),
        "criteria": {
            "tempo": (10, "band", (110, 200, 80, 260), "BPM (ideal 110-200)"),
            "sensible": (20, "ramp", (0, 0.1), "de notas sobre la sensible (7 natural, ideal 10%+)"),
            "escalas": (20, "ramp", (0, 0.4), "de las notas rápidas avanzan por pasos (ideal 40%+)"),
            "expresivo": (15, "ramp", (0, 0.2), "de notas con bend, vibrato, slide o legato (ideal 20%+)"),
            "agudo": (15, "ramp", (0.3, 0.7), "de notas por encima de la octava grave (ideal 70%)"),
            "palm_mute": (10, "band", (0.0, 0.4, 0.0, 0.8), "con palm mute (ideal hasta 40%)"),
            "repeticion": (10, "band", (0.2, 0.6, 0.0, 0.9), "de compases repetidos (ideal 20-60%)"),
        },
    },
}


def _band(x, ideal_lo, ideal_hi, zero_lo, zero_hi):
    """1 dentro del rango ideal y baja linealmente a 0 en los extremos."""
    if ideal_lo <= x <= ideal_hi:
        return 1.0
    if x < ideal_lo:
        return max(0.0, (x - zero_lo) / (ideal_lo - zero_lo))
    return max(0.0, (zero_hi - x) / (zero_hi - ideal_hi))


def _ramp(x, lo, hi):
    return min(1.0, max(0.0, (x - lo) / (hi - lo)))


def _bar_sig(m):
    return tuple((b["rest"], b["ticks"], tuple(sorted(n["pitch"] for n in b["notes"]))) for b in m["beats"])


def _has_rhythm_feel(m):
    ticks = [b["ticks"] for b in m["beats"] if not b["rest"]]
    run = 0
    for i, t in enumerate(ticks):
        run = run + 1 if t == 240 else 0
        if run >= 4:
            return True
        if t == 480 and ticks[i + 1:i + 3] == [240, 240]:
            return True  # galope
        if t == 240 and ticks[i + 1:i + 3] == [240, 480]:
            return True  # galope invertido
    return False


def _scalar_steps(bars):
    """Fracción de notas rápidas consecutivas que avanzan por pasos de 1 a 2 semitonos."""
    fast = steps = 0
    for m in bars:
        prev = None
        for b in m["beats"]:
            if b["rest"] or not b["notes"] or b["ticks"] > 240:
                prev = None
                continue
            p = max(n["pitch"] for n in b["notes"])
            if prev is not None:
                fast += 1
                steps += 1 <= abs(p - prev) <= 2
            prev = p
    return steps / fast if fast else 0.0


def _features(idea: dict) -> dict | None:
    tracks = idea.get("tracks") or [{"kind": "guitar", "measures": idea["measures"]}]
    guitars = [t for t in tracks if t.get("kind", "guitar") == "guitar"]
    bars = guitars[0]["measures"]
    notes_beats = [b for m in bars for b in m["beats"] if not b["rest"] and b["notes"]]
    if not notes_beats:
        return None
    pitches = [n["pitch"] for b in notes_beats for n in b["notes"]]
    low, total = min(pitches), len(notes_beats)
    all_notes = [n for b in notes_beats for n in b["notes"]]
    techs = {t for g in guitars for m in g["measures"] for b in m["beats"] for n in b["notes"]
             for t in n["tech"]} - {"palm_mute"}
    repeated = sum(c - 1 for c in Counter(_bar_sig(m) for m in bars).values()) / len(bars)
    return {
        "tempo": idea["tempo"],
        "palm_mute": sum("palm_mute" in b["notes"][0]["tech"] for b in notes_beats) / total,
        "color": sum(any((n["pitch"] - low) % 12 in (1, 6) for b in m["beats"] for n in b["notes"])
                     for m in bars) / len(bars),
        "drive": sum(b["ticks"] <= 480 for b in notes_beats) / total,
        "repeticion": repeated,
        "tecnicas": len(techs),
        "registro": sum(p <= low + 12 for p in pitches) / len(pitches),
        "ritmo": sum(_has_rhythm_feel(m) for m in bars) / len(bars),
        "tremolo": sum("tremolo" in n["tech"] for n in all_notes) / len(all_notes),
        "acordes": sum(len(b["notes"]) > 1 for b in notes_beats) / total,
        "expresivo": sum(bool(EXPRESSIVE & set(n["tech"])) for n in all_notes) / len(all_notes),
        "sensible": sum((p - low) % 12 == 11 for p in pitches) / len(pitches),
        "escalas": _scalar_steps(bars),
        "agudo": sum(p > low + 12 for p in pitches) / len(pitches),
    }


def score_idea(idea: dict, style: str = "thrash") -> dict:
    spec = STYLES[style]
    feats = _features(idea)
    if feats is None:
        return {"score": 0, "details": [], "style": style, "label": spec["label"]}
    details = []
    for name, (weight, kind, params, text) in spec["criteria"].items():
        s = (_band if kind == "band" else _ramp)(feats[name], *params)
        value = feats[name]
        shown = str(value) if name in ("tempo", "tecnicas") else f"{round(value * 100)}%"
        details.append({"name": name, "score": round(s * weight), "max": weight, "hint": f"{shown} {text}"})
    return {"score": sum(d["score"] for d in details), "details": details, "style": style, "label": spec["label"]}


def best_of(make, candidates: int, style: str = "thrash") -> dict:
    """Genera varias ideas y devuelve la de mayor puntuación, con su desglose."""
    best = None
    for _ in range(max(1, candidates)):
        idea = make()
        idea["thrashness"] = score_idea(idea, style)
        if best is None or idea["thrashness"]["score"] > best["thrashness"]["score"]:
            best = idea
    return best
