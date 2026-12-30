import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { KeyValuePipe, NgTemplateOutlet } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { PlayBeat, PlayTrack, Player } from './player';

const API = 'http://localhost:8000/api';

interface SongSummary { id: string; title: string; artist: string; filename: string; tempo: number; }
interface Riff { name: string; bars: number; times: number; first_bar: number; tab: string; }
interface IdeaSummary { id: string; name: string; key: string; tempo: number; bars: number; full: boolean; }
interface ArrPart { idea_id: string; section: string; repeats: number; }
interface ModeGuess { root_name: string; scale: string; label: string; coverage: number; }
interface Reverse {
  mode: ModeGuess; alternatives: ModeGuess[]; summary: string;
  degrees: { by_degree: Record<string, number>; outside_scale: number };
  harmony: { progression: string; loop: { chords: string; times: number } | null; moves: [string, number][]; distinct: string[] };
  resources: { id: string; name: string; lesson: string; evidence: string }[];
}
interface Lesson { id: string; category: string; title: string; summary: string; body: string[]; example: string; tip: string; }
interface ScaleInfo {
  root: string; scale: string; label: string; notes: string[]; degrees: string[]; intervals: number[]; formula: string; steps: string[];
  mood?: string; brightness?: number; characteristic?: string[]; key?: string; compare?: string; use?: string; tip?: string;
}
interface BoardNote { x: number; y: number; label: string; kind: 'root' | 'char' | 'scale'; dim: boolean; pitch: number; }
interface Board {
  w: number; h: number; strings: { y: number; w: number; name: string }[]; frets: { x: number; n: number; mx: number }[];
  dots: { x: number; y: number }[]; notes: BoardNote[]; nutX: number; zone: { x: number; w: number } | null;
}
const OPEN_STRINGS = [64, 59, 55, 50, 45, 40];
const STRING_NAMES = ['e', 'B', 'G', 'D', 'A', 'E'];
const BOARD_FRETS = 15;
const ZONES: Record<string, [number, number]> = { all: [0, 15], z1: [0, 5], z2: [3, 8], z3: [5, 10], z4: [7, 12], z5: [10, 15] };
const SCALE_LESSON: Record<string, string> = {
  phrygian: 'frigio', phrygian_dominant: 'frigio', harmonic_minor: 'menor-armonica', melodic_minor: 'menor-armonica',
  minor_pentatonic: 'pentatonicas', major_pentatonic: 'pentatonicas', blues: 'pentatonicas'
};
interface TrackAnalysis {
  name: string;
  reverse: Reverse;
  key: { root_name: string; scale: string; coverage: number };
  rhythm: Record<string, number>;
  chords: Record<string, number>;
  techniques: Record<string, number>;
  top_intervals: [number, number][];
  rest_ratio: number;
  structure: { measures: number; labels: string; unique_measures: number; repetition_ratio: number;
    sections: { name: string; start: number; length: number }[];
    riffs: Riff[]; bar_riffs: number[]; outline: string };
}
interface Analysis extends SongSummary { time_signatures: string[]; tracks: TrackAnalysis[]; }
interface GenMeasure { label: string; degrees: string[]; characteristic: string[]; beats: PlayBeat[]; }
interface Generated { tempo: number; key: string; structure: string; tab: string; tuning: number[];
  measures: GenMeasure[]; scale_bars: number[]; tracks?: PlayTrack[];
  thrashness?: { score: number; label: string; details: { name: string; score: number; max: number; hint: string }[] };
  sections?: { name: string; start: number; length: number; time?: string; tempo?: string }[];
  explanations?: SoloExplain[]; backing?: string[]; vocal?: Vocal; }
interface Vocal {
  style: string; register: string; key: string; notes: string[]; tab: string;
  phrases: { from: number; to: number; role: string; syllables: number; range?: string; why: string; section?: string }[];
  score: { score: number; label: string; details: { name: string; score: number; max: number; hint: string }[] };
}
interface AccOptions { drums: Record<string, string>; bass: Record<string, string>; voice_styles: Record<string, string>; registers: Record<string, string>; }
interface SoloExplain { from: number; to: number; chord: string; scale: string; why: string; }
interface SoloMode { root_name: string; label: string; coverage: number; scale: string; root: number; }
interface SoloBase {
  tracks: { index: number; name: string; kind: string; bars: number }[]; mode: SoloMode; alternatives: SoloMode[];
  bars: number; tempo: number; has_drums: boolean; chords: string[]; explanations: SoloExplain[];
  sections: { name: string; start: number; length: number }[]; }

@Component({
  selector: 'app-root',
  imports: [FormsModule, KeyValuePipe, NgTemplateOutlet],
  templateUrl: './app.html',
  styleUrl: './app.scss'
})
export class App {
  private http = inject(HttpClient);

  tab = signal<'home' | 'library' | 'generate' | 'theory' | 'arranger' | 'solos'>('home');
  savedMsg = signal('');
  soloSong = '';
  soloTrack = 1;
  soloMode = 0;
  soloStyle = 'metal';
  soloDiff = 'medium';
  soloFrom = 1;
  soloTo = 16;
  soloCands = 8;
  soloTempo: number | null = null;
  soloBacking = true;
  soloBase = signal<SoloBase | null>(null);
  solo = signal<Generated | null>(null);
  acc = signal<AccOptions>({ drums: {}, bass: {}, voice_styles: {}, registers: {} });
  drumPattern = 'thrash';
  withBass = true;
  bassStyle = 'double';
  fills = true;
  voiceStyle = 'melodic';
  voiceRegister = 'mid';
  readonly keepOrder = () => 0;
  ideas = signal<IdeaSummary[]>([]);
  parts = signal<ArrPart[]>(JSON.parse(localStorage.getItem('arrangement') ?? '[]'));
  built = signal<Generated | null>(null);
  ideaName = '';
  selFrom = 1;
  selTo = 1;
  newBars = 4;
  readonly sectionNames = ['Intro', 'Verso', 'Pre-estribillo', 'Estribillo', 'Puente', 'Solo', 'Interludio', 'Breakdown', 'Final'];
  lessons = signal<Lesson[]>([]);
  scaleList = signal<{ id: string; label: string }[]>([]);
  lesson = signal<Lesson | null>(null);
  scaleInfo = signal<ScaleInfo | null>(null);
  board = signal<Board | null>(null);
  boardShow: 'degrees' | 'notes' = 'degrees';
  boardZone = 'all';
  readonly zones = [['all', 'Todo el mástil'], ['z1', 'Trastes 0–5'], ['z2', 'Trastes 3–8'], ['z3', 'Trastes 5–10'], ['z4', 'Trastes 7–12'], ['z5', 'Trastes 10–15']];
  readLessons = signal<string[]>(JSON.parse(localStorage.getItem('readLessons') ?? '[]'));
  expRoot = 'E';
  expScale = 'phrygian';
  songs = signal<SongSummary[]>([]);
  selected = signal<Analysis | null>(null);
  chosen = signal<Set<string>>(new Set());
  result = signal<Generated | null>(null);
  busy = signal(false);
  playing = signal(false);
  riffSel = signal<{ track: number; riff: number } | null>(null);
  private player = new Player();
  error = signal('');

  root = 'E';
  scale = '';
  bars = 4;
  variety: number | null = null;
  mode: 'ideas' | 'thrash' | 'solo' | 'full' | 'template' | 'chords' = 'ideas';
  quality = 'thrash';
  chordBars = 1;
  varKind = 'transpose';
  varAmount = 2;
  varTarget = 'phrygian';
  readonly styleList = [
    { id: 'thrash', label: 'Thrash metal' }, { id: 'death', label: 'Death metal' },
    { id: 'heavy', label: 'Heavy metal clásico' }, { id: 'neoclassical', label: 'Neoclásico' }];
  readonly scaleOptions = [
    { id: 'major', label: 'Mayor' }, { id: 'dorian', label: 'Dórico' }, { id: 'phrygian', label: 'Frigio' },
    { id: 'lydian', label: 'Lidio' }, { id: 'mixolydian', label: 'Mixolidio' }, { id: 'minor', label: 'Menor natural' },
    { id: 'locrian', label: 'Locrio' }, { id: 'harmonic_minor', label: 'Menor armónica' },
    { id: 'phrygian_dominant', label: 'Frigio dominante' }];
  tplMode = 0;
  fullStyle: 'thrash' | 'reference' = 'thrash';
  soloRoot = '';
  tempo: number | null = null;
  progression = 'Em C D B';
  baseSong = '';
  baseTrack = 1;
  repeats = 2;
  candidates = 8;
  readonly notes = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
  readonly scales = ['', 'minor', 'phrygian', 'harmonic_minor', 'minor_pentatonic', 'major', 'locrian'];

  constructor() {
    this.refresh();
    this.loadIdeas();
    this.http.get<AccOptions>(`${API}/accompany/options`).subscribe({ next: o => this.acc.set(o), error: this.fail });
  }

  private target(which: 'result' | 'solo') { return which === 'solo' ? this.solo : this.result; }

  private accompany(which: 'result' | 'solo', path: string, body: object) {
    const sig = this.target(which);
    const idea = sig();
    if (!idea) return;
    this.error.set('');
    this.busy.set(true);
    this.stopPlayback();
    this.http.post<Generated>(`${API}/accompany/${path}`, { idea, ...body }).subscribe({
      next: r => { this.busy.set(false); sig.set(r); }, error: this.fail
    });
  }

  addRhythm(which: 'result' | 'solo') {
    this.accompany(which, 'rhythm', {
      pattern: this.drumPattern, with_bass: this.withBass, bass_style: this.bassStyle, fills: this.fills
    });
  }

  addVocal(which: 'result' | 'solo') {
    this.accompany(which, 'vocal', { style: this.voiceStyle, voice_register: this.voiceRegister });
  }

  removeTrack(which: 'result' | 'solo', index: number) {
    const sig = this.target(which);
    const r = sig();
    if (!r?.tracks || index === 0) return;
    this.stopPlayback();
    const removed = r.tracks[index];
    const next: Generated = { ...r, tracks: r.tracks.filter((_, i) => i !== index) };
    if (removed.instrument === 53) delete next.vocal;
    sig.set(next);
  }

  openIdea(i: IdeaSummary) {
    this.error.set('');
    this.http.get<Generated>(`${API}/ideas/${i.id}`).subscribe({
      next: idea => { this.stopPlayback(); this.result.set(idea); this.go('generate'); }, error: this.fail
    });
  }

  loadIdeas() {
    this.http.get<IdeaSummary[]>(`${API}/ideas`).subscribe({ next: i => this.ideas.set(i), error: this.fail });
  }

  savedRef = signal<unknown>(null);
  private ready() {
    if (!this.ideaName.trim()) this.ideaName = `Idea ${this.ideas().length + 1}`;
    setTimeout(() => document.getElementById('result-top')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);
  }

  saveIdea(r = this.result()) {
    if (!r || !this.ideaName.trim()) return;
    this.http.post<IdeaSummary>(`${API}/ideas`, { name: this.ideaName, idea: r }).subscribe({
      next: () => {
        this.savedMsg.set('');
        this.savedRef.set(r);
        this.ideaName = ''; this.loadIdeas();
      }, error: this.fail
    });
  }

  useAsReference(id: string) {
    this.mode = 'ideas';
    this.chosen.set(new Set([id]));
    this.go('generate');
  }

  useAsBase(id: string) {
    this.soloSong = id;
    this.soloBase.set(null);
    this.solo.set(null);
    this.go('solos');
  }

  go(t: 'home' | 'library' | 'generate' | 'theory' | 'arranger' | 'solos') {
    this.error.set('');
    this.savedMsg.set('');
    if (t === 'arranger') this.loadIdeas();
    if (t === 'solos') this.refresh();
    if (t === 'theory') return this.openTheory();
    this.tab.set(t);
  }

  deleteIdea(i: IdeaSummary) {
    this.http.delete(`${API}/ideas/${i.id}`).subscribe({
      next: () => { this.setParts(this.parts().filter(p => p.idea_id !== i.id)); this.loadIdeas(); }, error: this.fail
    });
  }

  makeVariation() {
    const r = this.result();
    if (!r) return;
    this.error.set('');
    this.stopPlayback();
    this.http.post<Generated>(`${API}/variation`, {
      idea: r, kind: this.varKind, start: this.selFrom, end: this.selTo,
      amount: this.varAmount, target: this.varKind === 'modulate' ? this.varTarget : null
    }).subscribe({ next: g => { this.result.set(g); this.selFrom = 1; this.selTo = g.measures.length; }, error: this.fail });
  }

  // primer clic marca el compás; el segundo, el final del rango
  pickBar(n: number) {
    if (this.selFrom === this.selTo && n > this.selFrom) this.selTo = n;
    else { this.selFrom = n; this.selTo = n; }
  }
  inSel(n: number) { return n >= this.selFrom && n <= this.selTo; }

  saveSelection() {
    const r = this.result();
    if (!r || !this.ideaName.trim()) return;
    this.http.post(`${API}/ideas/slice`, { idea: r, start: this.selFrom, end: this.selTo }).subscribe({
      next: frag => this.http.post(`${API}/ideas`, { name: this.ideaName, idea: frag }).subscribe({
        next: () => { this.ideaName = ''; this.loadIdeas(); }, error: this.fail }),
      error: this.fail
    });
  }

  continueFromSelection() {
    const r = this.result();
    if (!r) return;
    this.error.set('');
    this.stopPlayback();
    this.http.post<Generated>(`${API}/ideas/continue`, {
      idea: r, start: this.selFrom, end: this.selTo, bars: this.newBars
    }).subscribe({ next: g => { this.result.set(g); this.selFrom = this.selTo = 1; }, error: this.fail });
  }

  ideaTitle(id: string) { return this.ideas().find(i => i.id === id)?.name ?? '(idea eliminada)'; }

  private setParts(p: ArrPart[]) {
    this.parts.set(p);
    localStorage.setItem('arrangement', JSON.stringify(p));
    this.built.set(null);
  }

  addPart(i: IdeaSummary) {
    const last = this.parts().at(-1);
    const next = last ? Math.min(this.sectionNames.indexOf(last.section) + 1, this.sectionNames.length - 1) : 0;
    this.setParts([...this.parts(), { idea_id: i.id, section: this.sectionNames[Math.max(next, 0)], repeats: 1 }]);
  }
  changeRepeats(k: number, d: number) {
    const p = [...this.parts()];
    p[k] = { ...p[k], repeats: Math.min(16, Math.max(1, p[k].repeats + d)) };
    this.setParts(p);
  }
  partBars(p: ArrPart) { return (this.ideas().find(i => i.id === p.idea_id)?.bars ?? 0) * p.repeats; }
  get totalBars() { return this.parts().reduce((a, p) => a + this.partBars(p), 0); }
  removePart(k: number) { this.setParts(this.parts().filter((_, j) => j !== k)); }
  editPart() { this.setParts([...this.parts()]); }
  movePart(k: number, d: number) {
    const p = [...this.parts()], j = k + d;
    if (j < 0 || j >= p.length) return;
    [p[k], p[j]] = [p[j], p[k]];
    this.setParts(p);
  }

  build() {
    this.error.set('');
    this.busy.set(true);
    this.stopPlayback();
    this.http.post<Generated>(`${API}/arrangement/build`, { parts: this.parts().filter(p => this.ideas().some(i => i.id === p.idea_id)) })
      .subscribe({ next: b => { this.busy.set(false); this.built.set(b); }, error: this.fail });
  }

  get categories() { return [...new Set(this.lessons().map(l => l.category))]; }
  inCategory(c: string) { return this.lessons().filter(l => l.category === c); }

  openTheory(lessonId?: string) {
    this.tab.set('theory');
    const pick = () => this.lesson.set(this.lessons().find(l => l.id === lessonId) ?? this.lesson() ?? this.lessons()[0] ?? null);
    if (this.lessons().length) { pick(); this.explore(); return; }
    this.http.get<{ lessons: Lesson[]; scales: { id: string; label: string }[] }>(`${API}/theory`).subscribe({
      next: r => { this.lessons.set(r.lessons); this.scaleList.set(r.scales); pick(); this.explore(); },
      error: this.fail
    });
  }

  explore() {
    this.http.get<ScaleInfo>(`${API}/theory/scale`, { params: { root: this.expRoot, scale: this.expScale } })
      .subscribe({ next: s => { this.scaleInfo.set(s); this.buildBoard(); }, error: this.fail });
  }

  buildBoard() {
    const s = this.scaleInfo();
    if (!s) return;
    const L = 56, R = 20, top = 26, gap = 30, W = 1000;
    const span = 1 - Math.pow(2, -BOARD_FRETS / 12);
    const edge = (n: number) => L + (W - L - R) * (1 - Math.pow(2, -n / 12)) / span;
    const rootPc = this.notes.indexOf(s.root);
    const [z0, z1] = ZONES[this.boardZone] ?? ZONES['all'];
    const notes: BoardNote[] = [];
    OPEN_STRINGS.forEach((open, si) => {
      for (let f = 0; f <= BOARD_FRETS; f++) {
        const pitch = open + f;
        const k = s.intervals.indexOf(((pitch % 12) - rootPc + 12) % 12);
        if (k < 0) continue;
        const deg = s.degrees[k];
        notes.push({
          x: f === 0 ? L - 20 : (edge(f - 1) + edge(f)) / 2, y: top + si * gap,
          label: this.boardShow === 'degrees' ? deg : this.notes[pitch % 12],
          kind: k === 0 ? 'root' : (s.characteristic ?? []).includes(deg) ? 'char' : 'scale',
          dim: f < z0 || f > z1, pitch
        });
      }
    });
    const mid = top + 2.5 * gap;
    const dots = [3, 5, 7, 9, 12, 15].flatMap(n => {
      const x = (edge(n - 1) + edge(n)) / 2;
      return n === 12 ? [{ x, y: mid - gap }, { x, y: mid + gap }] : [{ x, y: mid }];
    });
    this.board.set({
      w: W, h: top * 2 + 5 * gap + 24, nutX: L,
      strings: OPEN_STRINGS.map((_, i) => ({ y: top + i * gap, w: 1 + i * 0.45, name: STRING_NAMES[i] })),
      frets: Array.from({ length: BOARD_FRETS }, (_, i) => ({ x: edge(i + 1), n: i + 1, mx: (edge(i) + edge(i + 1)) / 2 })),
      dots, notes,
      zone: this.boardZone === 'all' ? null : { x: z0 === 0 ? L - 36 : edge(z0), w: edge(z1) - (z0 === 0 ? L - 36 : edge(z0)) }
    });
  }

  playNote(n: BoardNote) { this.player.preview([n.pitch], 0.5); }

  playScale() {
    const s = this.scaleInfo();
    if (!s) return;
    const base = 40 + ((this.notes.indexOf(s.root) - 4 + 12) % 12);
    this.player.preview([...s.intervals.map(i => base + i), base + 12]);
  }

  useScaleInIdeas() {
    const s = this.scaleInfo();
    if (!s) return;
    this.root = s.root;
    this.scale = this.scales.includes(s.scale) ? s.scale : '';
    this.mode = 'thrash';
    this.go('generate');
  }

  scaleLesson() { return SCALE_LESSON[this.expScale] ?? 'modos'; }
  isRead(id: string) { return this.readLessons().includes(id); }
  toggleRead(id: string, onlyMark = false) {
    const cur = this.readLessons();
    if (onlyMark && cur.includes(id)) return;
    const next = cur.includes(id) ? cur.filter(x => x !== id) : [...cur, id];
    this.readLessons.set(next);
    localStorage.setItem('readLessons', JSON.stringify(next));
  }
  lessonStep(d: number) {
    const all = this.lessons(), i = all.findIndex(l => l.id === this.lesson()?.id), j = i + d;
    if (j >= 0 && j < all.length) this.lesson.set(all[j]);
  }
  get lessonIndex() { return this.lessons().findIndex(l => l.id === this.lesson()?.id); }

  exploreMode(root: string, scale: string) {
    this.expRoot = root; this.expScale = scale;
    this.openTheory('modos');
  }

  degreeEntries(t: TrackAnalysis) { return Object.entries(t.reverse.degrees.by_degree); }

  private fail = (e: any) => { this.busy.set(false); this.error.set(e?.error?.detail ?? 'Error de conexión con el backend'); };

  refresh() {
    this.http.get<SongSummary[]>(`${API}/songs`).subscribe({ next: s => this.songs.set(s), error: this.fail });
  }

  upload(ev: Event) {
    const input = ev.target as HTMLInputElement;
    if (!input.files?.length) return;
    this.error.set('');
    this.busy.set(true);
    const form = new FormData();
    form.append('file', input.files[0]);
    this.http.post<Analysis>(`${API}/songs`, form).subscribe({
      next: a => { this.busy.set(false); this.selected.set(a); this.refresh(); },
      error: this.fail
    });
    input.value = '';
  }

  open(s: SongSummary) {
    this.http.get<Analysis>(`${API}/songs/${s.id}`).subscribe({ next: a => this.selected.set(a), error: this.fail });
  }

  remove(s: SongSummary) {
    this.http.delete(`${API}/songs/${s.id}`).subscribe({
      next: () => {
        if (this.selected()?.id === s.id) this.selected.set(null);
        this.toggle(s.id, false);
        this.refresh();
      }, error: this.fail
    });
  }

  toggle(id: string, on: boolean) {
    const next = new Set(this.chosen());
    if (on) next.add(id); else next.delete(id);
    this.chosen.set(next);
  }

  readonly modeHelp: Record<string, string> = {
    ideas: 'Mezcla y recombina el estilo de las canciones que elijas como referencia.',
    thrash: 'Crea riffs desde cero con las reglas del estilo y elige el que mejor puntúa.',
    chords: 'Escribes los acordes y la app crea riffs que los siguen.',
    solo: 'Crea un solo sobre una progresión escrita o sobre una canción tuya.',
    full: 'Crea una canción completa con sus secciones.',
    template: 'Reutiliza el modo y la armonía de una canción analizada con notas y ritmo nuevos.'
  };

  // Qué falta completar para poder generar (vacío = listo).
  get missing(): string {
    const refs = this.mode === 'ideas' || (this.mode === 'full' && this.fullStyle === 'reference');
    if (refs && !this.chosen().size) return 'Elige al menos una canción de referencia.';
    if (this.mode === 'solo' && !this.baseSong && !this.progression.trim()) return 'Escribe una progresión o elige una canción base.';
    if (this.mode === 'chords' && !this.progression.trim()) return 'Escribe los acordes.';
    if (this.mode === 'template' && !this.baseSong) return 'Elige la canción analizada.';
    return '';
  }

  generate() {
    this.error.set('');
    this.busy.set(true);
    this.stopPlayback();
    const done = { next: (r: Generated) => { this.busy.set(false); this.result.set(r); this.ready(); }, error: this.fail };
    if (this.mode === 'thrash') {
      this.http.post<Generated>(`${API}/generate/thrash`, {
        root: this.root, scale: this.scale || null, bars_per_riff: this.bars, tempo: this.tempo || null,
        candidates: this.candidates, quality: this.quality
      }).subscribe(done);
    } else if (this.mode === 'chords') {
      this.http.post<Generated>(`${API}/generate/chords`, {
        progression: this.progression.split(/[\s,|-]+/).filter(Boolean), scale: this.scale || null,
        bars_per_chord: this.chordBars, repeats: this.repeats, tempo: this.tempo || null,
        candidates: this.candidates, quality: this.quality
      }).subscribe(done);
    } else if (this.mode === 'full') {
      this.http.post<Generated>(`${API}/generate/full`, {
        style: this.fullStyle, root: this.root, scale: this.scale || null, riff_bars: this.bars,
        tempo: this.tempo || null, song_ids: [...this.chosen()], candidates: this.candidates, quality: this.quality
      }).subscribe(done);
    } else if (this.mode === 'template') {
      this.http.post<Generated>(`${API}/generate/template`, {
        song_id: this.baseSong, track: Math.max(0, this.baseTrack - 1), mode_index: this.tplMode,
        tempo: this.tempo || null
      }).subscribe(done);
    } else if (this.mode === 'solo') {
      this.http.post<Generated>(`${API}/generate/solo`, {
        root: this.soloRoot || null, scale: this.scale || null, tempo: this.tempo || null,
        repeats: this.repeats, song_id: this.baseSong || null, track: Math.max(0, this.baseTrack - 1),
        progression: this.progression.split(/[\s,|-]+/).filter(Boolean)
      }).subscribe(done);
    } else {
      this.http.post<Generated>(`${API}/generate`, {
        song_ids: [...this.chosen()], root: this.root, scale: this.scale || null, bars_per_riff: this.bars,
        variety: this.variety
      }).subscribe(done);
    }
  }

  private soloBody() {
    return {
      song_id: this.soloSong, track: Math.max(0, this.soloTrack - 1), mode_index: this.soloMode,
      style: this.soloStyle, start: Math.max(1, this.soloFrom), end: Math.max(1, this.soloTo)
    };
  }

  analyzeBase() {
    if (!this.soloSong) return;
    this.error.set('');
    this.busy.set(true);
    this.http.post<SoloBase>(`${API}/solos/analyze`, this.soloBody()).subscribe({
      next: b => { this.busy.set(false); this.soloBase.set(b); this.soloTo = Math.min(Math.max(this.soloTo, 1), b.bars); },
      error: this.fail
    });
  }

  generateSolo() {
    if (!this.soloSong) return;
    this.error.set('');
    this.busy.set(true);
    this.stopPlayback();
    this.http.post<Generated>(`${API}/solos/generate`, {
      ...this.soloBody(), difficulty: this.soloDiff, candidates: this.soloCands,
      tempo: this.soloTempo || null, with_backing: this.soloBacking
    }).subscribe({ next: r => { this.busy.set(false); this.solo.set(r); this.ready(); }, error: this.fail });
  }

  exportGp(r = this.result()) { this.download(r, 'export', 'cancion.gp5', 'No se pudo exportar a Guitar Pro'); }
  exportMidi(r = this.result()) { this.download(r, 'export/midi', 'cancion.mid', 'No se pudo exportar a MIDI'); }

  togglePlay(r = this.result()) {
    if (!r) return;
    if (this.playing()) return this.stopPlayback();
    this.playing.set(true);
    this.player.start(r, () => this.playing.set(false));
  }

  stopPlayback() { this.player.stop(); this.playing.set(false); }

  private download(r: Generated | null, path: string, filename: string, failure: string) {
    if (!r) return;
    this.error.set('');
    this.http.post(`${API}/${path}`, { tempo: r.tempo, tuning: r.tuning, measures: r.measures, tracks: r.tracks ?? null },
      { responseType: 'blob' }).subscribe({
      next: blob => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url; a.download = filename; a.click();
        URL.revokeObjectURL(url);
      },
      error: () => this.error.set(failure)
    });
  }

  // -1 = parte sin repetir, -2 = silencio
  color(r: number) { return r === -1 ? '#4a4f5e' : r === -2 ? '#1b1e27' : `hsl(${(r * 137) % 360} 65% 55%)`; }
  pick(track: number, riff: number) {
    const s = this.riffSel();
    this.riffSel.set(s?.track === track && s.riff === riff ? null : { track, riff });
  }
  dim(track: number, r: number) { const s = this.riffSel(); return !!s && s.track === track && s.riff !== r; }
  selRiff(track: number, t: TrackAnalysis) {
    const s = this.riffSel();
    return s?.track === track ? t.structure.riffs[s.riff] : null;
  }
  cellTitle(t: TrackAnalysis, r: number, i: number) {
    return `Compás ${i + 1} · ` + (r >= 0 ? t.structure.riffs[r].name : r === -2 ? 'silencio' : 'parte sin repetir');
  }

  pct(v: number) { return Math.round(v * 100); }
  maxOf(o: Record<string, number>) { return Math.max(1, ...Object.values(o)); }
}
