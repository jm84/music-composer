// Reproductor sencillo con Web Audio: sintetiza guitarra, bajo y batería sin librerías externas.
export interface PlayNote { string: number; fret: number; tech?: string[]; }
export interface PlayBeat { rest: boolean; ticks: number; notes: PlayNote[]; }
export interface PlayMeasure { beats: PlayBeat[]; tempo?: number; }
export interface PlayTrack {
  name?: string;
  kind: 'guitar' | 'bass' | 'drums'; tuning: number[]; instrument?: number; measures: PlayMeasure[];
}
export interface PlayIdea { tempo: number; tuning: number[]; measures: PlayMeasure[]; tracks?: PlayTrack[]; }

interface Ev { time: number; dur: number; kind: PlayTrack['kind']; clean: boolean; voice: boolean; pitch: number; tech: string[]; }

const TICKS_PER_BEAT = 960;
const LOOKAHEAD = 1.0;
const CLEAN_GUITAR = 27;
const VOICE = 53;
const TOM_FREQ: Record<number, number> = { 48: 170, 45: 125, 43: 95 };

export class Player {
  private ctx?: AudioContext;
  private timer?: number;
  private master!: GainNode;
  private distBus!: GainNode;
  private cleanBus!: GainNode;
  private noise!: AudioBuffer;

  start(idea: PlayIdea, onEnd: () => void) {
    this.stop();
    const tracks = idea.tracks ?? [{ kind: 'guitar', tuning: idea.tuning, measures: idea.measures } as PlayTrack];
    const events: Ev[] = [];
    const bars: { start: number; spt: number }[] = [];
    let t = 0, bpm = idea.tempo;
    for (const m of tracks[0].measures) {
      if (m.tempo) bpm = m.tempo;
      const spt = 60 / (bpm * TICKS_PER_BEAT);
      bars.push({ start: t, spt });
      t += m.beats.reduce((a, b) => a + b.ticks, 0) * spt;
    }
    const total = t;
    for (const tr of tracks) {
      tr.measures.forEach((m, i) => {
        const { start, spt } = bars[i];
        let pos = 0;
        for (const b of m.beats) {
          if (!b.rest) {
            for (const n of b.notes) {
              const pitch = tr.kind === 'drums' ? n.fret : tr.tuning[n.string - 1] + n.fret;
              events.push({ time: start + pos * spt, dur: b.ticks * spt, kind: tr.kind,
                clean: tr.instrument === CLEAN_GUITAR, voice: tr.instrument === VOICE, pitch, tech: n.tech ?? [] });
            }
          }
          pos += b.ticks;
        }
      });
    }
    events.sort((a, b) => a.time - b.time);

    const ctx = new AudioContext();
    this.ctx = ctx;
    this.buildGraph(ctx);
    const t0 = ctx.currentTime + 0.2;
    let idx = 0;
    this.timer = window.setInterval(() => {
      const now = ctx.currentTime - t0;
      while (idx < events.length && events[idx].time < now + LOOKAHEAD) {
        this.play(ctx, events[idx], t0 + events[idx].time);
        idx++;
      }
      if (idx >= events.length && now > total + 1) { this.stop(); onEnd(); }
    }, 200);
  }

  // Toca notas MIDI sueltas (una nota o una escala) con la guitarra limpia.
  preview(pitches: number[], step = 0.32) {
    this.stop();
    const ctx = new AudioContext();
    this.ctx = ctx;
    this.buildGraph(ctx);
    const t0 = ctx.currentTime + 0.05;
    pitches.forEach((pitch, i) => this.play(ctx, { time: 0, dur: step * 1.6, kind: 'guitar', clean: true, voice: false, pitch, tech: [] }, t0 + i * step));
    this.timer = window.setTimeout(() => this.stop(), (pitches.length * step + 1.5) * 1000);
  }

  stop() {
    if (this.timer !== undefined) { clearInterval(this.timer); clearTimeout(this.timer); }
    this.timer = undefined;
    this.ctx?.close();
    this.ctx = undefined;
  }

  private buildGraph(ctx: AudioContext) {
    const comp = ctx.createDynamicsCompressor();
    this.master = ctx.createGain();
    this.master.gain.value = 0.5;
    this.master.connect(comp).connect(ctx.destination);

    const shaper = ctx.createWaveShaper();
    const curve = new Float32Array(1024);
    for (let i = 0; i < curve.length; i++) curve[i] = Math.tanh(((i / 512) - 1) * 25);
    shaper.curve = curve;
    const lpf = ctx.createBiquadFilter();
    lpf.type = 'lowpass';
    lpf.frequency.value = 3200;
    const post = ctx.createGain();
    post.gain.value = 0.3;
    this.distBus = ctx.createGain();
    this.distBus.connect(shaper).connect(lpf).connect(post).connect(this.master);
    this.cleanBus = ctx.createGain();
    this.cleanBus.gain.value = 0.5;
    this.cleanBus.connect(this.master);

    this.noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }

  private play(ctx: AudioContext, e: Ev, when: number) {
    if (e.kind === 'drums') return this.drum(ctx, e.pitch, when);
    if (e.voice) return this.sing(ctx, e, when);
    const freq = 440 * Math.pow(2, (e.pitch - 69) / 12);
    const muted = e.tech.includes('palm_mute');
    const dead = e.tech.includes('dead');
    const dur = Math.max(0.03, e.dur * (dead ? 0.25 : muted ? 0.55 : 0.95));
    const osc = ctx.createOscillator();
    const env = ctx.createGain();
    osc.frequency.value = freq;
    osc.type = e.kind === 'bass' ? 'sawtooth' : e.clean ? 'triangle' : 'sawtooth';
    const peak = dead ? 0.15 : 0.45;
    env.gain.setValueAtTime(0, when);
    env.gain.linearRampToValueAtTime(peak, when + 0.005);
    env.gain.setValueAtTime(peak, when + dur);
    env.gain.linearRampToValueAtTime(0, when + dur + 0.04);
    osc.connect(env);
    if (e.kind === 'bass') {
      const lp = ctx.createBiquadFilter();
      lp.type = 'lowpass';
      lp.frequency.value = 600;
      env.connect(lp).connect(this.master);
    } else {
      env.connect(e.clean ? this.cleanBus : this.distBus);
    }
    osc.start(when);
    osc.stop(when + dur + 0.05);
  }

  private sing(ctx: AudioContext, e: Ev, when: number) {
    const freq = 440 * Math.pow(2, (e.pitch - 69) / 12);
    const dur = Math.max(0.08, e.dur * 0.95);
    const osc = ctx.createOscillator();
    osc.type = 'triangle';
    osc.frequency.value = freq;
    if (e.tech.includes('vibrato') || dur > 0.6) {
      const lfo = ctx.createOscillator();
      const depth = ctx.createGain();
      lfo.frequency.value = 5.5;
      depth.gain.value = freq * 0.012;
      lfo.connect(depth).connect(osc.frequency);
      lfo.start(when + 0.15);
      lfo.stop(when + dur + 0.1);
    }
    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 2200;
    const env = ctx.createGain();
    env.gain.setValueAtTime(0, when);
    env.gain.linearRampToValueAtTime(0.4, when + 0.04);
    env.gain.setValueAtTime(0.4, when + dur);
    env.gain.linearRampToValueAtTime(0, when + dur + 0.08);
    osc.connect(lp).connect(env).connect(this.master);
    osc.start(when);
    osc.stop(when + dur + 0.1);
  }

  private drum(ctx: AudioContext, pitch: number, when: number) {
    const burst = (type: BiquadFilterType, freq: number, len: number, vol: number) => {
      const src = ctx.createBufferSource();
      src.buffer = this.noise;
      const f = ctx.createBiquadFilter();
      f.type = type;
      f.frequency.value = freq;
      const g = ctx.createGain();
      g.gain.setValueAtTime(vol, when);
      g.gain.exponentialRampToValueAtTime(0.001, when + len);
      src.connect(f).connect(g).connect(this.master);
      src.start(when);
      src.stop(when + len);
    };
    const tone = (from: number, to: number, len: number, vol: number) => {
      const o = ctx.createOscillator();
      o.frequency.setValueAtTime(from, when);
      o.frequency.exponentialRampToValueAtTime(to, when + len);
      const g = ctx.createGain();
      g.gain.setValueAtTime(vol, when);
      g.gain.exponentialRampToValueAtTime(0.001, when + len);
      o.connect(g).connect(this.master);
      o.start(when);
      o.stop(when + len);
    };
    if (pitch === 36) tone(140, 45, 0.12, 0.9);
    else if (pitch === 38) { burst('bandpass', 1800, 0.15, 0.6); tone(220, 150, 0.08, 0.4); }
    else if (pitch === 42) burst('highpass', 7000, 0.05, 0.3);
    else if (pitch === 49) burst('highpass', 5000, 0.9, 0.35);
    else if (TOM_FREQ[pitch]) tone(TOM_FREQ[pitch], TOM_FREQ[pitch] * 0.6, 0.2, 0.7);
  }
}
