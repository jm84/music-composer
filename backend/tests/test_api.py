import pytest

from app.reverse import MODES
from app.theory import SCALE_FACTS, scale_info
from tests.conftest import bar_ticks


# ---------- teorÃ­a ----------

def test_every_scale_has_consistent_facts():
    for scale in MODES:
        info = scale_info("E", scale)
        assert len(info["notes"]) == len(info["degrees"]) == len(info["steps"])
        assert sum({"S": 1, "T": 2, "T+S": 3}[s] for s in info["steps"]) == 12
        assert 1 <= info["brightness"] <= 7
        for deg in info["characteristic"]:
            assert deg in info["degrees"], f"{scale}: {deg} no pertenece a la escala"


def test_lydian_shows_sharp_four():
    assert "#4" in scale_info("C", "lydian")["degrees"]


def test_scale_endpoint_rejects_bad_input(client):
    assert client.get("/api/theory/scale", params={"root": "H", "scale": "minor"}).status_code == 422
    assert client.get("/api/theory/scale", params={"root": "E", "scale": "nope"}).status_code == 422
    assert set(SCALE_FACTS) <= set(MODES)


def test_theory_lessons(client):
    body = client.get("/api/theory").json()
    assert body["lessons"] and body["scales"]
    assert all({"id", "title", "body", "example", "tip"} <= set(l) for l in body["lessons"])


# ---------- generaciÃ³n y exportaciÃ³n ----------

def test_thrash_generation_and_export(client, idea):
    assert idea["measures"] and idea["thrashness"]["score"] >= 0
    assert client.post("/api/export", json=idea).content[:4] != b""
    midi = client.post("/api/export/midi", json=idea)
    assert midi.status_code == 200 and midi.content[:4] == b"MThd"


def test_candidates_are_clamped(client):
    assert client.post("/api/generate/thrash", json={"candidates": 999}).status_code == 200


@pytest.mark.parametrize("kind", ["invert", "transpose", "rhythm", "augment", "diminish"])
def test_variations(client, idea, kind):
    r = client.post("/api/variation", json={"idea": idea, "kind": kind, "start": 1, "end": 2, "amount": 2})
    assert r.status_code == 200, r.text
    assert r.json()["measures"]


def test_variation_rejects_bad_range(client, idea):
    assert client.post("/api/variation", json={"idea": idea, "kind": "invert", "start": 1, "end": 999}).status_code == 422


def test_chords_generation(client):
    r = client.post("/api/generate/chords", json={"progression": ["Em", "C", "D", "B"], "candidates": 2})
    assert r.status_code == 200
    assert client.post("/api/generate/chords", json={"progression": ["Zz"], "candidates": 1}).status_code == 422


def test_full_song(client):
    r = client.post("/api/generate/full", json={})
    assert r.status_code == 200, r.text
    assert r.json()["measures"]


# ---------- baterÃ­a, bajo y voz ----------

def test_rhythm_section_matches_guitar_length(client, idea):
    r = client.post("/api/accompany/rhythm", json={"idea": idea, "pattern": "thrash", "with_bass": True})
    assert r.status_code == 200, r.text
    out = r.json()
    kinds = [t["kind"] for t in out["tracks"]]
    assert kinds == ["guitar", "bass", "drums"]
    n = len(out["tracks"][0]["measures"])
    for t in out["tracks"]:
        assert len(t["measures"]) == n
        assert [bar_ticks(m) for m in t["measures"]] == [bar_ticks(m) for m in out["tracks"][0]["measures"]]


def test_rhythm_replaces_instead_of_duplicating(client, idea):
    once = client.post("/api/accompany/rhythm", json={"idea": idea}).json()
    twice = client.post("/api/accompany/rhythm", json={"idea": once, "pattern": "half"}).json()
    assert [t["kind"] for t in twice["tracks"]].count("drums") == 1


def test_vocal_melody(client, idea):
    r = client.post("/api/accompany/vocal", json={"idea": idea, "candidates": 3})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["vocal"]["phrases"] and 0 <= out["vocal"]["score"]["score"] <= 100
    n = len(out["measures"])
    assert all(len(t["measures"]) == n for t in out["tracks"])


@pytest.mark.parametrize("path,body", [
    ("/api/accompany/rhythm", {"idea": {}}),
    ("/api/accompany/vocal", {"idea": {"measures": [], "tuning": [64]}}),
])
def test_accompany_rejects_invalid_idea(client, path, body):
    assert client.post(path, json=body).status_code == 422


def test_accompany_options(client):
    o = client.get("/api/accompany/options").json()
    assert o["drums"] and o["bass"] and o["voice_styles"] and o["registers"]


# ---------- ideas y arreglo ----------

def test_ideas_crud(client, idea):
    saved = client.post("/api/ideas", json={"name": "Mi riff", "idea": idea}).json()
    assert saved["bars"] == len(idea["measures"])
    assert [i["id"] for i in client.get("/api/ideas").json()] == [saved["id"]]
    assert client.put(f"/api/ideas/{saved['id']}", json={"name": "Otro"}).json()["name"] == "Otro"
    assert client.get(f"/api/ideas/{saved['id']}").json()["measures"]
    assert client.delete(f"/api/ideas/{saved['id']}").status_code == 200
    assert client.get("/api/ideas").json() == []


def test_save_rejects_invalid_and_bad_ids(client):
    assert client.post("/api/ideas", json={"name": "x", "idea": {}}).status_code == 422
    assert client.post("/api/ideas", json={"name": "", "idea": {}}).status_code == 422
    assert client.get("/api/ideas/..%2F..%2Fmain").status_code in (400, 404)


def test_slice_and_continue(client, idea):
    s = client.post("/api/ideas/slice", json={"idea": idea, "start": 2, "end": 3}).json()
    assert len(s["measures"]) == 2
    c = client.post("/api/ideas/continue", json={"idea": idea, "start": 1, "end": 2, "bars": 3}).json()
    assert len(c["measures"]) == 5
    assert client.post("/api/ideas/slice", json={"idea": idea, "start": 3, "end": 2}).status_code == 422


def test_arrangement_keeps_drums_across_mixed_ideas(client, idea):
    full = client.post("/api/accompany/rhythm", json={"idea": idea}).json()
    a = client.post("/api/ideas", json={"name": "A", "idea": full}).json()["id"]
    b = client.post("/api/ideas", json={"name": "B", "idea": idea}).json()["id"]
    r = client.post("/api/arrangement/build", json={"parts": [
        {"idea_id": a, "section": "Verso", "repeats": 2}, {"idea_id": b, "section": "Puente"}]})
    assert r.status_code == 200, r.text
    out = r.json()
    drums = next(t for t in out["tracks"] if t["kind"] == "drums")
    assert len(drums["measures"]) == len(out["measures"])
    assert client.post("/api/arrangement/build", json={"parts": []}).status_code == 400


# ---------- canciones subidas ----------

def test_upload_roundtrip_and_solos(client, idea):
    full = client.post("/api/accompany/rhythm", json={"idea": idea}).json()
    gp5 = client.post("/api/export", json=full).content
    up = client.post("/api/songs", files={"file": ("demo.gp5", gp5)})
    assert up.status_code == 200, up.text
    sid = up.json()["id"]
    assert client.get(f"/api/songs/{sid}").json()["tracks"]
    assert any(s["id"] == sid for s in client.get("/api/songs").json())
    base = client.post("/api/solos/analyze", json={"song_id": sid, "track": 0})
    assert base.status_code == 200, base.text
    solo = client.post("/api/solos/generate", json={"song_id": sid, "track": 0, "candidates": 2})
    assert solo.status_code == 200, solo.text
    assert client.delete(f"/api/songs/{sid}").status_code == 200
    assert client.get(f"/api/songs/{sid}").status_code == 404


def test_upload_validation(client):
    assert client.post("/api/songs", files={"file": ("x.txt", b"hola")}).status_code == 400
    assert client.post("/api/songs", files={"file": ("x.gp5", b"basura")}).status_code == 422
    assert client.get("/api/songs/not-an-id").status_code == 400
