"""Convierte una idea generada en un archivo Guitar Pro 5 (.gp5)."""
import io

import guitarpro as gp

Q = gp.Duration.quarterTime  # 960 ticks por negra

# (ticks, value, dotted), de mayor a menor
_DURATIONS = [(t, v, d) for v in (1, 2, 4, 8, 16, 32, 64)
              for d, t in ((True, Q * 4 // v * 3 // 2), (False, Q * 4 // v))]
_DURATIONS.sort(reverse=True)


def _split(ticks: int):
    """Descompone ticks en duraciones representables por Guitar Pro."""
    out = []
    while ticks > 0:
        for t, v, d in _DURATIONS:
            if t <= ticks:
                out.append(gp.Duration(v, d))
                ticks -= t
                break
        else:
            break
    return out


def _time_signature(bar_ticks: int, time=None):
    if time:
        return gp.TimeSignature(time[0], gp.Duration(time[1]))
    if bar_ticks % Q == 0:
        return gp.TimeSignature(bar_ticks // Q, gp.Duration(4))
    return gp.TimeSignature(max(1, bar_ticks // (Q // 2)), gp.Duration(8))


def _apply_techniques(gn, techs):
    if "palm_mute" in techs:
        gn.effect.palmMute = True
    if "dead" in techs:
        gn.type = gp.NoteType.dead
    if "harmonic" in techs:
        gn.effect.harmonic = gp.PinchHarmonic()
    if "slide" in techs:
        gn.effect.slides = [gp.SlideType.shiftSlideTo]
    if "hammer" in techs:
        gn.effect.hammer = True
    if "vibrato" in techs:
        gn.effect.vibrato = True
    if "bend" in techs:  # bend de un tono
        gn.effect.bend = gp.BendEffect(type=gp.BendType.bend, value=2, points=[
            gp.BendPoint(0, 0), gp.BendPoint(6, 2), gp.BendPoint(12, 2)])
    if "tremolo" in techs:
        gn.effect.tremoloPicking = gp.TremoloPickingEffect(gp.Duration(32))


def _fill_track(track, headers, measures, with_tempo=False):
    drums = track.isPercussionTrack
    track.measures = []
    for header, m in zip(headers, measures):
        measure = gp.Measure(track, header)
        track.measures.append(measure)
        voice = measure.voices[0]
        voice.beats = []
        for b in m["beats"]:
            for i, dur in enumerate(_split(b["ticks"])):
                beat = gp.Beat(voice, duration=dur)
                if b["rest"]:
                    beat.status = gp.BeatStatus.rest
                else:
                    beat.status = gp.BeatStatus.normal
                    for note in b["notes"]:
                        if i and drums:
                            continue  # un golpe de batería no se liga
                        gn = gp.Note(beat, value=note["fret"], string=note["string"],
                                     type=gp.NoteType.tie if i else gp.NoteType.normal)
                        if not i:
                            _apply_techniques(gn, note.get("tech", []))
                        beat.notes.append(gn)
                if with_tempo and m.get("tempo") and b is m["beats"][0] and not i:
                    beat.effect.mixTableChange = gp.MixTableChange(
                        tempo=gp.MixTableItem(int(m["tempo"]), 0), hideTempo=False)
                voice.beats.append(beat)


def _new_track(song, number, spec):
    kind = spec.get("kind", "guitar")
    if kind == "drums":
        channel = gp.MidiChannel(channel=9, effectChannel=10, instrument=0)
    else:
        channel = gp.MidiChannel(channel=(number - 1) * 2, effectChannel=(number - 1) * 2 + 1,
                                 instrument=34 if kind == "bass" else spec.get("instrument") or 30)
    track = gp.Track(song, number=number, name=spec.get("name", f"Pista {number}"),
                     isPercussionTrack=kind == "drums", channel=channel)
    track.strings = [gp.GuitarString(i + 1, v) for i, v in enumerate(spec.get("tuning") or [0] * 6)]
    return track


def generated_to_gp5(idea: dict, title: str = "Idea generada") -> bytes:
    specs = idea.get("tracks") or [{"name": "Guitarra", "kind": "guitar",
                                    "tuning": idea["tuning"], "measures": idea["measures"]}]
    song = gp.Song()
    song.title = title
    song.tempo = int(idea["tempo"])

    song.measureHeaders = []
    start = Q
    prev_section = None
    for n, m in enumerate(specs[0]["measures"], 1):
        bar_ticks = sum(b["ticks"] for b in m["beats"])
        header = gp.MeasureHeader(number=n, start=start,
                                  timeSignature=_time_signature(bar_ticks, m.get("time")))
        if m.get("section") and m["section"] != prev_section:
            header.marker = gp.Marker(title=m["section"], color=gp.Color(255, 0, 0))
        prev_section = m.get("section") or prev_section
        song.measureHeaders.append(header)
        start += bar_ticks

    song.tracks = []
    for number, spec in enumerate(specs, 1):
        track = _new_track(song, number, spec)
        song.tracks.append(track)
        _fill_track(track, song.measureHeaders, spec["measures"], with_tempo=number == 1)

    buf = io.BytesIO()
    gp.write(song, buf, version=(5, 1, 0))
    return buf.getvalue()
