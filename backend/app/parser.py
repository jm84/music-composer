"""Convierte un archivo Guitar Pro en una estructura normalizada (solo pistas melódicas)."""
import guitarpro

TICKS_PER_QUARTER = 960


def _note_techniques(note) -> list[str]:
    e = note.effect
    techs = []
    if e.palmMute:
        techs.append("palm_mute")
    if e.hammer:
        techs.append("hammer")
    if e.slides:
        techs.append("slide")
    if e.harmonic:
        techs.append("harmonic")
    if e.bend:
        techs.append("bend")
    if e.vibrato:
        techs.append("vibrato")
    if e.letRing:
        techs.append("let_ring")
    if note.type == guitarpro.NoteType.dead:
        techs.append("dead")
    return techs


def parse_gp(path: str) -> dict:
    song = guitarpro.parse(path)
    tracks, drums = [], []
    for track in song.tracks:
        percussion = track.isPercussionTrack
        tuning = [s.value for s in track.strings]  # MIDI por cuerda (1 = más aguda)
        measures = []
        for m in track.measures:
            beats = []
            for b in m.voices[0].beats:
                is_rest = b.status == guitarpro.BeatStatus.rest or not b.notes
                notes = []
                for n in b.notes:
                    if n.type == guitarpro.NoteType.rest:
                        continue
                    notes.append({
                        "string": n.string,
                        "fret": n.value,
                        "pitch": n.value if percussion else tuning[n.string - 1] + n.value,
                        "tech": _note_techniques(n),
                    })
                beats.append({
                    "ticks": b.duration.time,
                    "rest": is_rest or not notes,
                    "notes": notes,
                })
            h = m.header
            measures.append({
                "time_sig": [h.timeSignature.numerator, h.timeSignature.denominator.value],
                "marker": h.marker.title if h.marker else None,
                "beats": beats,
            })
        instrument = track.channel.instrument
        if percussion:
            drums.append({"name": track.name, "kind": "drums", "tuning": [0] * 6, "measures": measures})
            continue
        kind = "bass" if len(tuning) <= 4 or 32 <= instrument <= 39 else "guitar"
        tracks.append({"name": track.name, "kind": kind, "instrument": instrument,
                       "tuning": tuning, "measures": measures})
    return {
        "title": song.title or "",
        "artist": song.artist or "",
        "tempo": song.tempo,
        "tracks": tracks,
        "drums": drums,
    }
