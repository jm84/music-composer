"""Ideas guardadas y armador de canciones a partir de ellas."""
import json
import re
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import random

from .accompany import ensure_tracks
from .analyzer import NOTE_NAMES
from .generator import _bar_degrees, render_tab
from .reverse import MODES, detect_modes
from .styles import STANDARD, THRASH_RHYTHMS, _thrash_bar

IDEAS = Path(__file__).resolve().parent.parent / "data" / "ideas"
IDEAS.mkdir(parents=True, exist_ok=True)
MAX_BARS = 400
MAX_TRACKS = 12

router = APIRouter(prefix="/api")


def _path(idea_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", idea_id):
        raise HTTPException(400, "id inválido")
    return IDEAS / f"{idea_id}.json"


def _load(idea_id: str) -> dict:
    p = _path(idea_id)
    if not p.exists():
        raise HTTPException(404, "idea no encontrada")
    return json.loads(p.read_text(encoding="utf-8"))


class SaveIdea(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    idea: dict


@router.post("/ideas")
def save_idea(req: SaveIdea):
    idea = req.idea
    if not isinstance(idea.get("measures"), list) or not idea["measures"] or "tempo" not in idea:
        raise HTTPException(422, "La idea no es válida")
    idea_id = uuid.uuid4().hex
    _path(idea_id).write_text(json.dumps(
        {"id": idea_id, "name": req.name.strip(), "created": time.time(), "idea": idea}), encoding="utf-8")
    return _summary(_load(idea_id))


def _summary(d: dict) -> dict:
    i = d["idea"]
    return {"id": d["id"], "name": d["name"], "key": i.get("key", ""), "tempo": i["tempo"],
            "bars": len(i["measures"]), "full": bool(i.get("tracks"))}


@router.get("/ideas")
def list_ideas():
    files = sorted(IDEAS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [_summary(json.loads(p.read_text(encoding="utf-8"))) for p in files]


@router.get("/ideas/{idea_id}")
def get_idea(idea_id: str):
    return _load(idea_id)["idea"]


class Rename(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@router.put("/ideas/{idea_id}")
def rename_idea(idea_id: str, req: Rename):
    d = _load(idea_id)
    d["name"] = req.name.strip()
    _path(idea_id).write_text(json.dumps(d), encoding="utf-8")
    return _summary(d)


@router.delete("/ideas/{idea_id}")
def delete_idea(idea_id: str):
    _load(idea_id)
    _path(idea_id).unlink()
    return {"ok": True}


class SliceRequest(BaseModel):
    idea: dict
    start: int = Field(ge=1)
    end: int = Field(ge=1)


def _slice(idea: dict, start: int, end: int) -> dict:
    n = len(idea.get("measures", []))
    if not 1 <= start <= end <= n:
        raise HTTPException(422, f"Rango inválido: la idea tiene {n} compases")
    out = {k: v for k, v in idea.items() if k not in ("sections", "vocal")}
    out["measures"] = idea["measures"][start - 1:end]
    if idea.get("tracks"):
        out["tracks"] = [{**t, "measures": t["measures"][start - 1:end]} for t in idea["tracks"]]
    out["scale_bars"] = [k for k, m in enumerate(out["measures"], 1) if m.get("characteristic")]
    out["structure"] = f"compases {start}-{end}"
    out["tab"] = render_tab(out["measures"], idea["tuning"])
    return out


@router.post("/ideas/slice")
def slice_idea(req: SliceRequest):
    return _slice(req.idea, req.start, req.end)


class ContinueRequest(BaseModel):
    idea: dict
    start: int = Field(ge=1)
    end: int = Field(ge=1)
    bars: int = Field(default=4, ge=1, le=16)


@router.post("/ideas/continue")
def continue_idea(req: ContinueRequest):
    """Conserva los compases elegidos y agrega compases nuevos en el mismo modo, partiendo de su última raíz."""
    out = _slice(req.idea, req.start, req.end)
    out.pop("tracks", None)  # los compases nuevos son solo de guitarra
    tuning = list(out["tuning"] or STANDARD)
    root_name, _, scale = str(out.get("key", "")).partition(" ")
    if root_name in NOTE_NAMES and scale in MODES:
        root_pc = NOTE_NAMES.index(root_name)
    else:
        guess = detect_modes({"measures": out["measures"]})[0]
        root_pc, scale = guess["root"], guess["scale"]
    ivs = MODES[scale][1]
    low = tuning[-1]
    tonic = low + ((root_pc - low) % 12)
    weights = {iv: 4 if iv in (1, 6) else 2 if iv == 7 else 1 for iv in ivs if iv}
    weights.setdefault(6, 1)
    last = [n["pitch"] for b in out["measures"][-1]["beats"] for n in b["notes"] if "pitch" in n]
    current = (min(last) - tonic) % 12 if last else 0  # la última raíz conservada marca el punto de partida

    for _ in range(req.bars):
        beats = _thrash_bar(random.choice(THRASH_RHYTHMS), tonic + current, tuning, weights)
        out["measures"].append({"label": "N", "beats": beats, **_bar_degrees(beats, tonic, scale)})
        current = random.choice([i for i in ivs if i != current]) if random.random() < 0.5 else 0
    out["key"] = f"{NOTE_NAMES[root_pc]} {scale}"
    out["structure"] = f"compases {req.start}-{req.end} + {req.bars} nuevos"
    out["scale_bars"] = [k for k, m in enumerate(out["measures"], 1) if m.get("characteristic")]
    out["tab"] = render_tab(out["measures"], tuning)
    return out


class Part(BaseModel):
    idea_id: str
    section: str = Field(default="Parte", max_length=40)
    repeats: int = Field(default=1, ge=1, le=16)


class Arrangement(BaseModel):
    parts: list[Part] = Field(max_length=64)


def _stamp_tempo(measures, tempo, first_tempo):
    """Marca el tempo de la parte en su primer compás para que los cambios se respeten."""
    if measures and tempo != first_tempo and not measures[0].get("tempo"):
        measures[0]["tempo"] = tempo


@router.post("/arrangement/build")
def build_arrangement(req: Arrangement):
    if not req.parts:
        raise HTTPException(400, "Agrega al menos una parte")
    ideas = [_load(p.idea_id)["idea"] for p in req.parts]
    first = ideas[0]
    measures, sections = [], []
    # pistas por nombre: la que una idea no tiene queda en silencio en sus compases
    specs, per_idea = {}, []
    for idea in ideas:
        ts = ensure_tracks(idea) if any(i.get("tracks") for i in ideas) else []
        per_idea.append({(t["name"], t.get("kind", "guitar")): t for t in ts})
        for key, t in ((k, t) for k, t in per_idea[-1].items()):
            specs.setdefault(key, {**t, "measures": []})
    if len(specs) > MAX_TRACKS:
        raise HTTPException(422, f"Máximo {MAX_TRACKS} pistas distintas entre las ideas")
    tracks = list(specs.values())

    for part, idea, own in zip(req.parts, ideas, per_idea):
        start = len(measures) + 1
        for _ in range(part.repeats):
            copy = json.loads(json.dumps(idea["measures"]))
            _stamp_tempo(copy, idea["tempo"], first["tempo"])
            for m in copy:
                m["label"] = part.section
            measures += copy
            for out in tracks:
                src = own.get((out["name"], out.get("kind", "guitar")))
                tc = json.loads(json.dumps(src["measures"])) if src else [
                    {"beats": [{"rest": True, "ticks": sum(b["ticks"] for b in m["beats"]), "notes": []}]}
                    for m in idea["measures"]]
                _stamp_tempo(tc, idea["tempo"], first["tempo"])
                out["measures"] += tc
        sections.append({"name": part.section, "start": start,
                         "length": len(measures) - start + 1})
        if len(measures) > MAX_BARS:
            raise HTTPException(422, f"Máximo {MAX_BARS} compases")

    out = {"tempo": first["tempo"], "key": first.get("key", ""), "tuning": first["tuning"],
           "structure": " · ".join(f"{p.section}{f' ×{p.repeats}' if p.repeats > 1 else ''}" for p in req.parts),
           "measures": measures, "sections": sections, "scale_bars": [],
           "tab": render_tab(measures, first["tuning"])}
    if tracks:
        out["tracks"] = tracks
    return out
