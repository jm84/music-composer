"""Generador de ideas: Markov de orden 2 sobre intervalos/duraciones + plantillas de estructura.

Aprende estadísticas (no copia): rechaza riffs que repitan secuencias largas del corpus.
"""
import random
from collections import Counter, defaultdict

from .analyzer import SCALES, NOTE_NAMES, analyze_structure, detect_scale, measure_fingerprint

NGRAM_LIMIT = 7  # secuencias de >= 7 notas idénticas al corpus se consideran copia
MAX_TRIES = 60
MAX_LEAP = 7      # salto melódico máximo (semitonos) entre notas consecutivas
MAX_SPAN = 17     # rango máximo sobre la raíz grave (semitonos)
MAX_FRET = 12     # traste máximo preferido
FORMS = ["AABA", "AABAAB", "ABABCB", "AABBAAB", "ABACABA"]  # un riff por letra
DEGREES = {0: "1", 1: "b2", 2: "2", 3: "b3", 4: "3", 5: "4", 6: "b5", 7: "5", 8: "b6", 9: "6", 10: "b7", 11: "7"}
# grados que distinguen a la escala de su vecina más común
CHARACTERISTIC = {"phrygian": [1], "locrian": [1, 6], "harmonic_minor": [11], "minor": [8], "major": [11]}


def _lead_events(track):
    """Lista por compás de (intervalo respecto de la raíz, ticks, palm_mute) por beat con notas."""
    key = detect_scale(Counter(n["pitch"] for m in track["measures"] for b in m["beats"] for n in b["notes"]))
    low = min((n["pitch"] for m in track["measures"] for b in m["beats"] for n in b["notes"]), default=0)
    root = low - ((low - key["root"]) % 12)  # raíz más grave presente
    out = []
    for m in track["measures"]:
        ev = []
        for b in m["beats"]:
            if b["rest"]:
                ev.append((None, b["ticks"], False))
            else:
                lead = min(b["notes"], key=lambda n: n["pitch"])
                ev.append((lead["pitch"] - root, b["ticks"], "palm_mute" in lead["tech"]))
        out.append(ev)
    return out, key


class Profile:
    def __init__(self, songs: list[dict]):
        self.trans = defaultdict(Counter)
        self.structures, self.tempos, self.scales = [], [], Counter()
        self.measure_ticks = Counter()
        self.pm_total = self.n_total = 0
        self.corpus_grams = set()
        self.tunings = Counter()
        for s in songs:
            self.tempos.append(s["tempo"])
            for t in s["tracks"]:
                if not t["measures"] or len(t["tuning"]) < 4:
                    continue
                events, key = _lead_events(t)
                if not events:
                    continue
                self.scales[key["scale"]] += 1
                self.tunings[tuple(t["tuning"])] += 1
                self.structures.append(analyze_structure(t)["labels"])
                notes_seq = []
                for ev in events:
                    self.measure_ticks[sum(e[1] for e in ev)] += 1
                    state = ("^", "^")
                    for e in ev:
                        sym = (e[0], e[1])
                        self.trans[state][(sym[0], sym[1], e[2])] += 1
                        state = (state[1], sym)
                        self.n_total += 1
                        self.pm_total += e[2]
                        if e[0] is not None:
                            notes_seq.append(e[0])
                for i in range(len(notes_seq) - NGRAM_LIMIT + 1):
                    self.corpus_grams.add(tuple(notes_seq[i:i + NGRAM_LIMIT]))

    @property
    def variety(self):
        """Con pocas notas distintas en las referencias, se explora más la escala."""
        distinct = {s[0] for c in self.trans.values() for s in c if s[0] is not None}
        return 0.35 if len(distinct) >= 6 else 0.6

    def empty(self):
        return not self.trans


def _sample(counter: Counter):
    items = list(counter.items())
    return random.choices([i[0] for i in items], weights=[i[1] for i in items])[0]


def _snap(interval, scale_ivs):
    pc = interval % 12
    best = min(scale_ivs, key=lambda s: min((pc - s) % 12, (s - pc) % 12))
    return interval - pc + best if abs(interval - pc - best) < 12 else interval


def _playable(options: Counter, ticks_left: int, prev_iv, prev_rest=False, max_rest=960):
    """Filtra transiciones que caben en el compás, sin saltos grandes ni notas fuera de rango."""
    ok = Counter()
    for (iv, ticks, pm), w in options.items():
        if ticks > ticks_left:
            continue
        if iv is None and (prev_rest or ticks > max_rest):
            continue
        if iv is not None:
            if not 0 <= iv <= MAX_SPAN:
                continue
            if prev_iv is not None and abs(iv - prev_iv) > MAX_LEAP:
                continue
        ok[(iv, ticks, pm)] = w
    return ok


def _explore(prev_iv, scale_ivs, char):
    """Nota nueva de la escala cerca de la anterior; pesa más la raíz, la quinta y el grado característico."""
    pool = [iv for iv in list(scale_ivs) + [i + 12 for i in scale_ivs] if iv <= MAX_SPAN]
    near = [iv for iv in pool if prev_iv is None or abs(iv - prev_iv) <= MAX_LEAP] or pool
    ws = [3 if iv % 12 == 0 or iv % 12 in char else 2 if iv % 12 == 7 else 1 for iv in near]
    return random.choices(near, ws)[0]


def _gen_riff(profile: Profile, measures: int, bar_ticks: int, scale_ivs, repeat_bias=0.5,
              variety=None, char=()):
    """Devuelve lista de compases; cada compás: lista de (interval|None, ticks, palm_mute)."""
    variety = profile.variety if variety is None else variety
    for _ in range(MAX_TRIES):
        riff, flat = [], []
        for _m in range(measures):
            if riff and random.random() < repeat_bias:
                riff.append(list(riff[-1]))  # repetición motívica propia
                flat += [e[0] for e in riff[-1] if e[0] is not None]
                continue
            state, bar, used = ("^", "^"), [], 0
            prev_rest = False
            prev_iv = next((e[0] for e in reversed(riff[-1]) if e[0] is not None), None) if riff else None
            while used < bar_ticks:
                left = bar_ticks - used
                options = _playable(profile.trans.get(state) or Counter(), left, prev_iv, prev_rest)
                if not options:
                    options = _playable(profile.trans[("^", "^")], left, prev_iv, prev_rest)
                if not options:
                    bar.append((None, left, False))  # lo que no cabe se rellena con silencio
                    break
                iv, ticks, pm = _sample(options)
                prev_rest = iv is None
                if iv is not None:
                    if random.random() < variety:
                        iv = _explore(prev_iv, scale_ivs, char)
                    iv = min(MAX_SPAN, max(0, _snap(iv, scale_ivs)))
                    if prev_iv is not None and abs(iv - prev_iv) > MAX_LEAP:
                        iv = prev_iv
                    prev_iv = iv
                bar.append((iv, ticks, pm))
                used += ticks
                state = (state[1], (iv, ticks))
            riff.append(bar)
            flat += [e[0] for e in bar if e[0] is not None]
        grams = {tuple(flat[i:i + NGRAM_LIMIT]) for i in range(len(flat) - NGRAM_LIMIT + 1)}
        if not (grams & profile.corpus_grams) and len(set(flat)) >= min(3, len(scale_ivs)):
            return riff
    return riff


def _to_fret(pitch, tuning, last=None, max_fret=MAX_FRET):
    """Elige cuerda/traste cercano a la posición anterior para que la mano se mueva poco."""
    cands = [(i + 1, pitch - t) for i, t in enumerate(tuning) if 0 <= pitch - t <= max_fret]
    if not cands:
        cands = [(i + 1, pitch - t) for i, t in enumerate(tuning) if 0 <= pitch - t <= 24]
    if not cands:
        return len(tuning), max(0, pitch - tuning[-1])
    ls, lf = last or (len(tuning), 3)
    return min(cands, key=lambda c: abs(c[1] - lf) * (0.3 if c[1] == 0 else 1) + 0.7 * abs(c[0] - ls))


def riff_to_bars(riff, root_pitch, tuning):
    """Convierte un riff de eventos (intervalo, ticks, palm_mute) en compases de beats con cuerda/traste."""
    last, bars = None, []
    for bar in riff:
        beats = []
        for iv, ticks, pm in bar:
            if iv is None:
                beats.append({"rest": True, "ticks": ticks, "notes": []})
            else:
                s, f = _to_fret(root_pitch + iv, tuning, last)
                last = (s, f if f else (last[1] if last else 3))
                beats.append({"rest": False, "ticks": ticks,
                              "notes": [{"string": s, "fret": f, "pitch": root_pitch + iv,
                                         "tech": ["palm_mute"] if pm else []}]})
        bars.append(beats)
    return bars


def generate_song(profile: Profile, root_name="E", scale=None, bars_per_riff=4, tuning=None,
                  variety=None) -> dict:
    if profile.empty():
        raise ValueError("Perfil vacío: analiza al menos una canción primero")
    scale = scale or profile.scales.most_common(1)[0][0]
    scale_ivs = SCALES[scale]
    tuning = list(tuning or profile.tunings.most_common(1)[0][0])
    root_pc = NOTE_NAMES.index(root_name)
    low = tuning[-1]
    root_pitch = low + ((root_pc - low) % 12)
    bar_ticks = profile.measure_ticks.most_common(1)[0][0]
    label_seq = random.choice(FORMS)  # una letra por riff: pocas partes, fáciles de memorizar
    riffs = {}
    measures = []
    i = 0
    while i < len(label_seq):
        lab = label_seq[i]
        if lab not in riffs:
            riffs[lab] = _gen_riff(profile, bars_per_riff, bar_ticks, scale_ivs, repeat_bias=0.3,
                                   variety=variety, char=CHARACTERISTIC.get(scale, []))
        riff = riffs[lab]
        for beats in riff_to_bars(riff, root_pitch, tuning):
            measures.append({"label": lab, "beats": beats, **_bar_degrees(beats, root_pitch, scale)})
        i += 1
    tempo = int(random.choice(profile.tempos)) if profile.tempos else 120
    marked = [k for k, m in enumerate(measures, 1) if m["characteristic"]]
    return {"tempo": tempo, "key": f"{root_name} {scale}", "tuning": tuning,
            "structure": label_seq, "measures": measures, "tab": render_tab(measures, tuning),
            "scale_bars": marked}


def _bar_degrees(beats, root_pitch, scale) -> dict:
    used = sorted({(n["pitch"] - root_pitch) % 12 for b in beats for n in b["notes"]})
    char = [DEGREES[d] for d in used if d in CHARACTERISTIC.get(scale, [])]
    return {"degrees": [DEGREES[d] for d in used], "characteristic": char}


TAB_MARKS = {"slide": "/", "hammer": "h", "bend": "b", "vibrato": "~", "harmonic": "*", "tremolo": "="}


def _note_txt(note) -> str:
    tech = note.get("tech", [])
    return ("x" if "dead" in tech else str(note["fret"])) + "".join(TAB_MARKS.get(t, "") for t in tech)


def render_tab(measures, tuning) -> str:
    n = len(tuning)
    rows = [[] for _ in range(n)]
    for m in measures:
        cols = ["" for _ in range(n)]
        for b in m["beats"]:
            w = 1 + max([len(_note_txt(x)) for x in b["notes"]] or [1])
            for s in range(n):
                note = next((x for x in b["notes"] if x["string"] == s + 1), None)
                txt = _note_txt(note) if note else "-"
                cols[s] += txt.ljust(w, "-")
        for s in range(n):
            rows[s].append(cols[s] + "|")
    names = [NOTE_NAMES[t % 12] for t in tuning]
    # una línea nueva cada 4 compases o al empezar una sección
    lines, prev = [], None
    for i, m in enumerate(measures):
        sec = m.get("section")
        if not lines or len(lines[-1][1]) == 4 or (sec and sec != prev):
            lines.append((sec if sec and sec != prev else None, []))
        lines[-1][1].append(i)
        prev = sec or prev
    out = []
    for title, idxs in lines:
        if title:
            out.append(f"[{title}]")
        for s in range(n):
            out.append(f"{names[s]:<2}|" + "".join(rows[s][i] for i in idxs))
        out.append("")
    return "\n".join(out)
