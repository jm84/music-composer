import json
import random
import re
import tempfile
import uuid
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .analyzer import analyze_song
from .exporter import generated_to_gp5
from .midi_export import generated_to_midi
from .generator import Profile, generate_song
from .ideas import router as ideas_router
from .parser import parse_gp
from .analyzer import NOTE_NAMES
from .song import generate_full_song
from .theory import LESSONS, scale_catalog, scale_info
from .thrashness import STYLES, best_of
from .styles import (generate_from_template, generate_riffs_on_chords, generate_solo, generate_thrash,
                     parse_chord, progression_from_track)
from .variations import make_variation
from .solos import analyze_base, generate_solo_idea
from .accompany import BASS_STYLES, DRUM_STYLES, add_rhythm_section
from .vocals import REGISTERS, VOICE_STYLES, add_vocal_melody

DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)
ALLOWED = {".gp3", ".gp4", ".gp5"}
MAX_BYTES = 10 * 1024 * 1024

app = FastAPI(title="Music Composer API")
app.include_router(ideas_router)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:4200"],
                   allow_methods=["*"], allow_headers=["*"])


def _load(song_id: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{32}", song_id):
        raise HTTPException(400, "id inválido")
    p = DATA / f"{song_id}.json"
    if not p.exists():
        raise HTTPException(404, "canción no encontrada")
    return json.loads(p.read_text(encoding="utf-8"))


@app.post("/api/songs")
async def upload(file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(400, "Formato soportado: .gp3, .gp4, .gp5")
    content = await file.read()
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "Archivo demasiado grande")
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content)
    try:
        song = parse_gp(tmp.name)
    except Exception as e:
        raise HTTPException(422, f"No se pudo leer el archivo: {e}")
    finally:
        try:
            Path(tmp.name).unlink(missing_ok=True)
        except OSError:  # en Windows el lector puede dejar el archivo abierto si falla
            pass
    song_id = uuid.uuid4().hex
    analysis = analyze_song(song)
    analysis["id"] = song_id
    analysis["filename"] = Path(file.filename).name
    (DATA / f"{song_id}.json").write_text(
        json.dumps({"song": song, "analysis": analysis}), encoding="utf-8")
    return analysis


@app.get("/api/songs")
def list_songs():
    out = []
    for p in sorted(DATA.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        a = json.loads(p.read_text(encoding="utf-8"))["analysis"]
        out.append({k: a[k] for k in ("id", "title", "artist", "filename", "tempo")})
    return out


@app.get("/api/songs/{song_id}")
def get_song(song_id: str):
    data = _load(song_id)
    # se recalcula para que los análisis guardados con versiones anteriores incluyan lo nuevo
    return {**analyze_song(data["song"]), "id": song_id, "filename": data["analysis"]["filename"]}


@app.get("/api/theory")
def theory():
    return {"lessons": LESSONS, "scales": scale_catalog()}


@app.get("/api/theory/scale")
def theory_scale(root: str = "E", scale: str = "phrygian"):
    try:
        return scale_info(root, scale)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.delete("/api/songs/{song_id}")
def delete_song(song_id: str):
    _load(song_id)
    (DATA / f"{song_id}.json").unlink()
    return {"ok": True}


class GenerateRequest(BaseModel):
    song_ids: list[str]
    root: str = "E"
    scale: str | None = None
    bars_per_riff: int = 4
    variety: float | None = None


@app.post("/api/generate")
def generate(req: GenerateRequest):
    if not req.song_ids:
        raise HTTPException(400, "Elige al menos una canción de referencia")
    songs = [_load(i)["song"] for i in req.song_ids]
    try:
        return generate_song(Profile(songs), req.root, req.scale,
                             max(1, min(req.bars_per_riff, 8)),
                             variety=None if req.variety is None else max(0.0, min(req.variety, 1.0)))
    except ValueError as e:
        raise HTTPException(422, str(e))


class ThrashRequest(BaseModel):
    root: str = "E"
    scale: str | None = None
    bars_per_riff: int = 4
    tempo: int | None = None
    candidates: int = 8
    quality: Literal["thrash", "death", "heavy", "neoclassical"] = "thrash"


@app.get("/api/styles")
def list_styles():
    return [{"id": k, "label": v["label"].replace("Thrash-ness", "Thrash metal")} for k, v in STYLES.items()]


@app.post("/api/generate/thrash")
def generate_thrash_riff(req: ThrashRequest):
    spec = STYLES[req.quality]
    try:
        return best_of(lambda: generate_thrash(
            req.root, req.scale or spec["scale"], max(1, min(req.bars_per_riff, 8)),
            max(60, min(req.tempo, 320)) if req.tempo else random.randint(*spec["tempo"]),
            style=req.quality),
            max(1, min(req.candidates, 30)), req.quality)
    except ValueError as e:
        raise HTTPException(422, str(e))


class ChordsRequest(BaseModel):
    progression: list[str] = Field(max_length=32)
    scale: str | None = None
    bars_per_chord: int = Field(default=1, ge=1, le=4)
    repeats: int = Field(default=2, ge=1, le=8)
    tempo: int | None = None
    candidates: int = 8
    quality: Literal["thrash", "death", "heavy", "neoclassical"] = "thrash"


@app.post("/api/generate/chords")
def generate_on_chords(req: ChordsRequest):
    spec = STYLES[req.quality]
    try:
        return best_of(lambda: generate_riffs_on_chords(
            req.progression, req.scale, req.bars_per_chord, req.repeats,
            max(60, min(req.tempo, 320)) if req.tempo else random.randint(*spec["tempo"]),
            style=req.quality),
            max(1, min(req.candidates, 30)), req.quality)
    except ValueError as e:
        raise HTTPException(422, str(e))


class VariationRequest(BaseModel):
    idea: dict
    kind: Literal["invert", "transpose", "rhythm", "augment", "diminish", "modulate"]
    start: int = Field(default=1, ge=1)
    end: int | None = Field(default=None, ge=1)
    amount: int = Field(default=0, ge=-12, le=12)
    target: str | None = None


@app.post("/api/variation")
def variation(req: VariationRequest):
    n = len(req.idea.get("measures", []))
    end = req.end or n
    if not 1 <= req.start <= end <= n:
        raise HTTPException(422, f"Rango inválido: la idea tiene {n} compases")
    try:
        return make_variation(req.idea, req.kind, req.start, end, req.amount, req.target)
    except ValueError as e:
        raise HTTPException(422, str(e))


class SoloRequest(BaseModel):
    root: str | None = None
    scale: str | None = None
    progression: list[str] = []
    song_id: str | None = None
    track: int = 0
    repeats: int = 1
    tempo: int | None = None


@app.post("/api/generate/solo")
def generate_solo_over_base(req: SoloRequest):
    try:
        key = None
        if req.song_id:
            prog, key = progression_from_track(_load(req.song_id)["song"], req.track)
        else:
            if len(req.progression) > 32:
                raise ValueError("Máximo 32 acordes")
            prog = [parse_chord(c) for c in req.progression]
        if not prog:
            raise ValueError("Falta la progresión de acordes")
        root_pc = NOTE_NAMES.index(req.root) if req.root in NOTE_NAMES else (key["root"] if key else prog[0][0])
        scale = req.scale or (key["scale"] if key else "minor")
        return generate_solo(prog, root_pc, scale, req.tempo and max(60, min(req.tempo, 320)),
                             repeats=max(1, min(req.repeats, 8)))
    except ValueError as e:
        raise HTTPException(422, str(e))


class RhythmRequest(BaseModel):
    idea: dict
    pattern: Literal[tuple(DRUM_STYLES)] = "thrash"
    with_bass: bool = True
    bass_style: Literal[tuple(BASS_STYLES)] = "double"
    fills: bool = True


class VocalRequest(BaseModel):
    idea: dict
    style: Literal[tuple(VOICE_STYLES)] = "melodic"
    voice_register: Literal[tuple(REGISTERS)] = "mid"
    candidates: int = Field(default=6, ge=1, le=30)


def _check_idea(idea: dict):
    if not isinstance(idea.get("measures"), list) or not idea["measures"] or not idea.get("tuning"):
        raise HTTPException(422, "La idea no es válida")
    if len(idea["measures"]) > 400:
        raise HTTPException(422, "La idea es demasiado larga")


@app.get("/api/accompany/options")
def accompany_options():
    return {"drums": DRUM_STYLES, "bass": BASS_STYLES,
            "voice_styles": {k: v["label"] for k, v in VOICE_STYLES.items()},
            "registers": {k: v[0] for k, v in REGISTERS.items()}}


@app.post("/api/accompany/rhythm")
def accompany_rhythm(req: RhythmRequest):
    _check_idea(req.idea)
    try:
        return add_rhythm_section(req.idea, req.pattern, req.with_bass, req.fills, req.bass_style)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/api/accompany/vocal")
def accompany_vocal(req: VocalRequest):
    _check_idea(req.idea)
    try:
        return add_vocal_melody(req.idea, req.style, req.voice_register, req.candidates)
    except ValueError as e:
        raise HTTPException(422, str(e))


class SoloAnalyzeRequest(BaseModel):
    song_id: str
    track: int = Field(default=0, ge=0)
    mode_index: int = Field(default=0, ge=0, le=2)
    style: Literal["metal", "neoclassical", "blues", "melodic"] = "metal"
    start: int = Field(default=1, ge=1)
    end: int | None = Field(default=None, ge=1)


class SoloGenRequest(SoloAnalyzeRequest):
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    candidates: int = Field(default=6, ge=1, le=30)
    tempo: int | None = None
    with_backing: bool = True


@app.post("/api/solos/analyze")
def solos_analyze(req: SoloAnalyzeRequest):
    try:
        return analyze_base(_load(req.song_id)["song"], req.track, req.mode_index, req.style, req.start, req.end)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/api/solos/generate")
def solos_generate(req: SoloGenRequest):
    try:
        return generate_solo_idea(_load(req.song_id)["song"], req.track, req.start, req.end, req.mode_index,
                                  req.style, req.difficulty, req.candidates,
                                  req.tempo and max(60, min(req.tempo, 320)), req.with_backing)
    except ValueError as e:
        raise HTTPException(422, str(e))


class TemplateRequest(BaseModel):
    song_id: str
    track: int = 0
    mode_index: int = 0
    tempo: int | None = None


@app.post("/api/generate/template")
def generate_template(req: TemplateRequest):
    try:
        return generate_from_template(_load(req.song_id)["song"], req.track, req.mode_index,
                                      req.tempo and max(60, min(req.tempo, 320)))
    except ValueError as e:
        raise HTTPException(422, str(e))


class FullSongRequest(BaseModel):
    style: Literal["thrash", "reference"] = "thrash"
    root: str = "E"
    scale: str | None = None
    riff_bars: int = 4
    tempo: int | None = None
    song_ids: list[str] = []
    candidates: int = 8
    quality: Literal["thrash", "death", "heavy", "neoclassical"] = "thrash"


@app.post("/api/generate/full")
def generate_full(req: FullSongRequest):
    profile = None
    if req.style == "reference":
        if not req.song_ids:
            raise HTTPException(400, "Elige al menos una canción de referencia")
        profile = Profile([_load(i)["song"] for i in req.song_ids])
    try:
        return best_of(lambda: generate_full_song(
            req.style, req.root, req.scale, max(1, min(req.riff_bars, 8)),
            req.tempo and max(60, min(req.tempo, 320)), profile, req.quality), max(1, min(req.candidates, 30)), req.quality)
    except ValueError as e:
        raise HTTPException(422, str(e))


class Note(BaseModel):
    string: int
    fret: int
    tech: list[str] = []


class Beat(BaseModel):
    rest: bool
    ticks: int
    notes: list[Note] = []


class Measure(BaseModel):
    beats: list[Beat]
    time: list[int] | None = Field(default=None, min_length=2, max_length=2)
    tempo: int | None = Field(default=None, ge=30, le=320)
    section: str | None = Field(default=None, max_length=40)


class ExportTrack(BaseModel):
    name: str = "Pista"
    kind: Literal["guitar", "bass", "drums"] = "guitar"
    tuning: list[int] = []
    instrument: int | None = Field(default=None, ge=0, le=127)
    measures: list[Measure]


class ExportRequest(BaseModel):
    tempo: int
    tuning: list[int] = []
    measures: list[Measure] = []
    tracks: list[ExportTrack] | None = Field(default=None, max_length=8)


@app.post("/api/export")
def export(req: ExportRequest):
    try:
        data = generated_to_gp5(req.model_dump())
    except Exception as e:
        raise HTTPException(422, f"No se pudo exportar: {e}")
    return Response(data, media_type="application/octet-stream",
                    headers={"Content-Disposition": 'attachment; filename="idea.gp5"'})


@app.post("/api/export/midi")
def export_midi(req: ExportRequest):
    try:
        data = generated_to_midi(req.model_dump())
    except Exception as e:
        raise HTTPException(422, f"No se pudo exportar: {e}")
    return Response(data, media_type="audio/midi",
                    headers={"Content-Disposition": 'attachment; filename="idea.mid"'})
