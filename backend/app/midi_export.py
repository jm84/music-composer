"""Exporta una idea generada a un archivo MIDI estándar (formato 1, 960 ticks por negra)."""
import struct

PPQ = 960
GM_PROGRAMS = {"guitar": 30, "bass": 34}  # guitarra distorsionada y bajo con púa


def _vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return kind + struct.pack(">I", len(payload)) + payload


def _track(events) -> bytes:
    """events: (tick, orden, bytes); los note-off (0) van antes que los note-on (1) en el mismo tick."""
    data, prev = b"", 0
    for tick, _, raw in sorted(events, key=lambda e: (e[0], e[1])):
        data += _vlq(tick - prev) + raw
        prev = tick
    return _chunk(b"MTrk", data + b"\x00\xff\x2f\x00")


def _meta(kind: int, payload: bytes) -> bytes:
    return bytes([0xFF, kind, len(payload)]) + payload


def _signature(ticks: int):
    return (ticks // PPQ, 4) if ticks % PPQ == 0 else (ticks // (PPQ // 2), 8)


def _conductor(idea, measures):
    ev = [(0, 0, _meta(0x51, struct.pack(">I", 60_000_000 // int(idea["tempo"]))[1:]))]
    tick, last_sig, last_section = 0, None, None
    for m in measures:
        ticks = sum(b["ticks"] for b in m["beats"])
        if m.get("section") and m["section"] != last_section:
            ev.append((tick, 0, _meta(0x06, m["section"].encode("utf-8"))))
            last_section = m["section"]
        sig = tuple(m.get("time") or _signature(ticks))
        if sig != last_sig:
            ev.append((tick, 0, _meta(0x58, bytes([sig[0], sig[1].bit_length() - 1, 24, 8]))))
            last_sig = sig
        if m.get("tempo") and tick:
            ev.append((tick, 0, _meta(0x51, struct.pack(">I", 60_000_000 // int(m["tempo"]))[1:])))
        elif m.get("tempo"):
            ev[0] = (0, 0, _meta(0x51, struct.pack(">I", 60_000_000 // int(m["tempo"]))[1:]))
        tick += ticks
    return _track(ev)


def _instrument_track(spec, channel):
    kind = spec.get("kind", "guitar")
    drums = kind == "drums"
    tuning = spec.get("tuning") or []
    ev = [(0, 0, _meta(0x03, spec.get("name", "Pista").encode("utf-8")))]
    if not drums:
        program = spec.get("instrument")
        program = GM_PROGRAMS.get(kind, 30) if program is None else program
        ev.append((0, 0, bytes([0xC0 | channel, program])))
    tick = 0
    for m in spec["measures"]:
        for b in m["beats"]:
            if not b["rest"]:
                for n in b["notes"]:
                    techs = n.get("tech", [])
                    pitch = n["fret"] if drums else tuning[n["string"] - 1] + n["fret"]
                    if not 0 <= pitch <= 127:
                        continue
                    if drums:
                        dur, vel = PPQ // 8, 100
                    elif "dead" in techs:
                        dur, vel = b["ticks"] * 3 // 10, 50
                    elif "palm_mute" in techs:
                        dur, vel = b["ticks"] * 6 // 10, 85
                    else:
                        dur, vel = b["ticks"] * 95 // 100, 105
                    dur = max(1, dur)
                    ev.append((tick, 1, bytes([0x90 | channel, pitch, vel])))
                    ev.append((tick + dur, 0, bytes([0x80 | channel, pitch, 0])))
            tick += b["ticks"]
    return _track(ev)


def generated_to_midi(idea: dict) -> bytes:
    specs = idea.get("tracks") or [{"name": "Guitarra", "kind": "guitar",
                                    "tuning": idea["tuning"], "measures": idea["measures"]}]
    chunks, channel = [_conductor(idea, specs[0]["measures"])], 0
    for spec in specs:
        if spec.get("kind") == "drums":
            chunks.append(_instrument_track(spec, 9))
        else:
            chunks.append(_instrument_track(spec, channel))
            channel += 1 if channel != 8 else 2  # el canal 9 es de batería
    header = _chunk(b"MThd", struct.pack(">HHH", 1, len(chunks), PPQ))
    return header + b"".join(chunks)
