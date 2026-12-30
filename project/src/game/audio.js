import { U, clamp } from './runtime.js';

// All sound is synthesised at runtime: original by construction, no samples to
// licence and nothing to download (ADR-006).

const NOTE = (n) => 440 * 2 ** ((n - 69) / 12);
// Slow D minor turnaround: Dm9, Bbmaj7, Gm9, A7sus4
const CHORDS = [
  { bass: 38, pad: [57, 60, 64, 65] },
  { bass: 34, pad: [57, 58, 62, 65] },
  { bass: 31, pad: [55, 58, 62, 69] },
  { bass: 33, pad: [55, 57, 62, 64] },
];
const SCALE = [62, 65, 67, 69, 72, 74, 77, 79];
const BEAT = 60 / 84;

export class Sound {
  constructor() {
    const AC = window.AudioContext || window.webkitAudioContext;
    this.ok = Boolean(AC);
    if (!this.ok) return;
    this.ctx = new AC();
    const c = this.ctx;
    this.master = c.createGain();
    this.master.gain.value = 0;
    const comp = c.createDynamicsCompressor();
    comp.threshold.value = -16;
    comp.ratio.value = 5;
    this.master.connect(comp).connect(c.destination);

    const bus = (g) => {
      const n = c.createGain();
      n.gain.value = g;
      n.connect(this.master);
      return n;
    };
    this.sfx = bus(0.85);
    this.music = bus(0.0);
    // the street outside, which walls muffle
    this.amb = c.createBiquadFilter();
    this.amb.type = 'lowpass';
    this.amb.frequency.value = 18000;
    this.out = bus(0.5);
    this.amb.connect(this.out);

    // shared echo gives the plucks and beeps some city around them
    this.echo = c.createDelay(1.5);
    this.echo.delayTime.value = BEAT * 0.75;
    const fb = c.createGain();
    fb.gain.value = 0.36;
    const lp = c.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 2100;
    this.echo.connect(lp).connect(fb).connect(this.echo);
    const wet = c.createGain();
    wet.gain.value = 0.5;
    lp.connect(wet).connect(this.master);

    const len = c.sampleRate * 2;
    this.noise = c.createBuffer(1, len, c.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;

    this.wind = this.loop('bandpass', 420, 0.7, this.sfx);
    this.hum = this.loop('lowpass', 170, 0.4, this.amb, 0.5);
    this.air = this.loop('bandpass', 900, 0.3, this.amb, 0.035);
    this.rain = this.loop('highpass', 2600, 0.2, this.amb);
    this.patter = this.loop('bandpass', 950, 0.5, this.amb);
    this.step = 0;
    this.nextBeat = 0;
    this.lift = 0;
  }

  loop(type, freq, q, out, gain = 0) {
    const c = this.ctx;
    const s = c.createBufferSource();
    s.buffer = this.noise;
    s.loop = true;
    const f = c.createBiquadFilter();
    f.type = type;
    f.frequency.value = freq;
    f.Q.value = q;
    const g = c.createGain();
    g.gain.value = gain;
    s.connect(f).connect(g).connect(out);
    s.start();
    return { f, g };
  }

  start(muted) {
    if (!this.ok) return;
    this.ctx.resume?.();
    this.mute(muted);
    this.nextBeat = this.ctx.currentTime + 0.1;
    this.music.gain.setTargetAtTime(0.42, this.ctx.currentTime, 2.5);
  }

  mute(m) {
    if (this.ok) this.master.gain.setTargetAtTime(m ? 0 : 0.8, this.ctx.currentTime, 0.08);
  }

  /** Make room for a recording that has its own sound. */
  duck(on) {
    if (this.ok) this.music.gain.setTargetAtTime(on ? 0.04 : 0.42, this.ctx.currentTime, 0.3);
  }

  pause(p) {
    if (!this.ok) return;
    if (p) this.ctx.suspend?.();
    else this.ctx.resume?.();
  }

  // ---- building blocks
  tone({ f, to = f, t = 0.2, type = 'sine', g = 0.2, at = 0, a = 0.004, out = this.sfx, echo = 0, lp = 0 }) {
    const c = this.ctx;
    const n = c.currentTime + at;
    const o = c.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(f, n);
    if (to !== f) o.frequency.exponentialRampToValueAtTime(Math.max(20, to), n + t);
    const v = c.createGain();
    v.gain.setValueAtTime(0.0001, n);
    v.gain.exponentialRampToValueAtTime(g, n + a);
    v.gain.exponentialRampToValueAtTime(0.0001, n + t);
    let tail = o;
    if (lp) {
      const fl = c.createBiquadFilter();
      fl.type = 'lowpass';
      fl.frequency.value = lp;
      tail = o.connect(fl);
    }
    tail.connect(v).connect(out);
    if (echo) {
      const e = c.createGain();
      e.gain.value = echo;
      v.connect(e).connect(this.echo);
    }
    o.start(n);
    o.stop(n + t + 0.03);
  }

  hiss({ f, to = f, t = 0.2, q = 1, g = 0.2, at = 0, type = 'bandpass', a = 0.005, out = this.sfx }) {
    const c = this.ctx;
    const n = c.currentTime + at;
    const s = c.createBufferSource();
    s.buffer = this.noise;
    const b = c.createBiquadFilter();
    b.type = type;
    b.Q.value = q;
    b.frequency.setValueAtTime(f, n);
    b.frequency.exponentialRampToValueAtTime(Math.max(30, to), n + t);
    const v = c.createGain();
    v.gain.setValueAtTime(0.0001, n);
    v.gain.exponentialRampToValueAtTime(g, n + a);
    v.gain.exponentialRampToValueAtTime(0.0001, n + t);
    s.connect(b).connect(v).connect(out);
    s.start(n, Math.random());
    s.stop(n + t + 0.03);
  }

  play(name, v = 1) {
    if (!this.ok || this.ctx.state !== 'running') return;
    const fx = {
      step: () => {
        this.hiss({ f: 900 + Math.random() * 500, to: 240, t: 0.07, g: 0.1 * v, q: 0.8 });
        this.tone({ f: 105, to: 60, t: 0.06, g: 0.13 * v });
      },
      jump: () => this.hiss({ f: 500, to: 1500, t: 0.16, g: 0.12 }),
      land: () => {
        const k = clamp(v / 24, 0.15, 1);
        this.tone({ f: 120, to: 38, t: 0.2 + 0.18 * k, g: 0.55 * k });
        this.hiss({ f: 1100, to: 160, t: 0.16 + 0.1 * k, g: 0.3 * k, q: 0.6 });
      },
      fire: () => {
        this.tone({ f: 1750, to: 260, t: 0.13, type: 'sawtooth', g: 0.11, lp: 3600, echo: 0.25 });
        this.hiss({ f: 5200, to: 900, t: 0.12, g: 0.2, q: 1.5 });
        this.tone({ f: 196, to: 233, t: 0.32, type: 'triangle', g: 0.13, at: 0.07 });
      },
      shoot: () => {
        this.tone({ f: 2100, to: 420, t: 0.09, type: 'sawtooth', g: 0.09, lp: 4200 });
        this.hiss({ f: 6200, to: 1400, t: 0.1, g: 0.2, q: 1.2 });
      },
      dash: () => {
        this.hiss({ f: 380, to: 3200, t: 0.32, g: 0.3, q: 0.9, a: 0.02 });
        this.tone({ f: 150, to: 60, t: 0.24, g: 0.22 });
      },
      boost: () => {
        this.play('dash');
        this.tone({ f: 260, to: 780, t: 0.3, type: 'triangle', g: 0.12, echo: 0.3 });
      },
      slam: () => {
        this.tone({ f: 92, to: 26, t: 0.7, g: 0.9 });
        this.hiss({ f: 900, to: 70, t: 0.5, g: 0.5, q: 0.5 });
        this.hiss({ f: 3800, to: 600, t: 0.22, g: 0.2, at: 0.04 });
      },
      knock: () => {
        this.play('car', 1.5);
        this.tone({ f: 140, to: 36, t: 0.35, g: 0.6 });
      },
      hit: () => this.tone({ f: 170, to: 50, t: 0.18, g: 0.3 * clamp(v / 12, 0.4, 1.4) }),
      // struck metal: inharmonic partials with a short ring
      pole: () => [1, 2.76, 5.4, 8.9].forEach((k, i) => this.tone({ f: 128 * k, t: 1.1 / (i + 1), g: (0.2 * v) / (i + 1), type: i ? 'sine' : 'triangle', echo: 0.12 })),
      clang: () => {
        [1, 1.52, 2.43, 3.9].forEach((k, i) => this.tone({ f: (300 + Math.random() * 60) * k, t: 0.34 / (i * 0.6 + 1), g: (0.13 * v) / (i + 1) }));
        this.hiss({ f: 2600, to: 900, t: 0.07, g: 0.14 * v });
      },
      wood: () => {
        this.tone({ f: 240, to: 130, t: 0.09, type: 'triangle', g: 0.26 * v });
        this.hiss({ f: 1500, to: 500, t: 0.07, g: 0.16 * v });
      },
      thud: () => {
        this.tone({ f: 130, to: 60, t: 0.12, g: 0.26 * v });
        this.hiss({ f: 700, to: 200, t: 0.09, g: 0.12 * v });
      },
      ball: () => this.tone({ f: 210, to: 96, t: 0.11, g: 0.34 * v }),
      car: () => {
        this.tone({ f: 118, to: 46, t: 0.22, g: 0.42 * v });
        this.hiss({ f: 1900, to: 300, t: 0.16, g: 0.26 * v, q: 0.6 });
        this.tone({ f: 420, to: 300, t: 0.2, type: 'triangle', g: 0.08 * v });
      },
      glass: () => {
        for (let i = 0; i < 7; i++) this.tone({ f: 2400 + Math.random() * 3600, t: 0.12 + Math.random() * 0.2, g: 0.035, at: Math.random() * 0.16 });
        this.hiss({ f: 6500, to: 2800, t: 0.25, g: 0.2, q: 0.7 });
      },
      alarm: () => {
        this.tone({ f: 740, t: 0.2, type: 'square', g: 0.03 * v, lp: 2200 });
        this.tone({ f: 988, t: 0.2, type: 'square', g: 0.03 * v, at: 0.22, lp: 2200 });
      },
      horn: () => [349, 440].forEach((f) => this.tone({ f, t: 0.42, type: 'sawtooth', g: 0.05 * v, lp: 1500, a: 0.02 })),
      zap: () => {
        for (let i = 0; i < 5; i++) this.hiss({ f: 3500 + Math.random() * 3000, t: 0.04, g: 0.16, q: 3, at: i * 0.05 + Math.random() * 0.03 });
        this.tone({ f: 100, t: 0.3, type: 'sawtooth', g: 0.07, lp: 900 });
      },
      burst: () => this.hiss({ f: 1100, to: 2200, t: 0.9 * v, g: 0.32 * v, q: 0.5, a: 0.02 }),
      thunder: () => {
        this.hiss({ f: 190, to: 45, t: 3.2, g: 0.75, q: 0.3, type: 'lowpass', a: 0.06 });
        this.tone({ f: 52, to: 26, t: 2.2, g: 0.35, a: 0.05 });
      },
      miss: () => this.tone({ f: 300, to: 190, t: 0.12, type: 'square', g: 0.03, lp: 900 }),
      release: () => this.hiss({ f: 700, to: 2600, t: 0.26, g: 0.16, q: 0.8, a: 0.05 }),
      zip: () => this.hiss({ f: 500, to: 3600, t: 0.5, g: 0.2, q: 2, a: 0.12 }),
      wall: () => this.play('land', 9),
      vault: () => this.play('jump'),
      beep: () => {
        this.tone({ f: 1318, t: 0.09, g: 0.13, echo: 0.6 });
        this.tone({ f: 1975, t: 0.16, g: 0.12, at: 0.09, echo: 0.7 });
      },
      holoOn: () => {
        this.tone({ f: 90, to: 720, t: 0.5, type: 'sawtooth', g: 0.05, lp: 1700, a: 0.08 });
        for (let i = 0; i < 6; i++) this.hiss({ f: 3000 + 900 * i, t: 0.03, g: 0.08, at: 0.05 + i * 0.055, q: 4 });
      },
      crt: () => {
        this.tone({ f: 2400, to: 45, t: 0.42, type: 'sawtooth', g: 0.1, lp: 3200 });
        this.hiss({ f: 7000, to: 200, t: 0.32, g: 0.22, q: 0.7 });
        this.tone({ f: 62, to: 34, t: 0.35, g: 0.5, at: 0.3 });
      },
      tick: () => this.tone({ f: 1500, t: 0.035, type: 'square', g: 0.022, lp: 3500 }),
      open: () => {
        this.tone({ f: 660, to: 990, t: 0.11, g: 0.09, echo: 0.4 });
        this.hiss({ f: 2400, to: 5000, t: 0.12, g: 0.05 });
      },
      subway: () => {
        this.hiss({ f: 90, to: 240, t: 5.5, g: 0.55, q: 0.4, type: 'lowpass', a: 2.6 });
        this.hiss({ f: 1800, to: 2700, t: 2.2, g: 0.05, q: 9, at: 3.2, a: 0.9 });
        for (let i = 0; i < 9; i++) this.tone({ f: 82, to: 52, t: 0.1, g: 0.16, at: 0.5 + i * i * 0.055 + i * 0.12 });
      },
      doors: () => [79, 75].forEach((q, i) => this.tone({ f: NOTE(q), t: 0.5, g: 0.1, at: i * 0.3, echo: 0.3 })),
      close: () => this.tone({ f: 880, to: 440, t: 0.13, g: 0.08, echo: 0.3 }),
      shard: () => [74, 78, 81, 86, 90].forEach((n, i) => this.tone({ f: NOTE(n), t: 0.42, type: 'triangle', g: 0.13, at: i * 0.06, echo: 0.55 })),
      ring: () => [69, 76, 81].forEach((n, i) => this.tone({ f: NOTE(n + v), t: 0.28, type: 'triangle', g: 0.15, at: i * 0.035, echo: 0.4 })),
      win: () => [62, 66, 69, 74, 78, 81, 86].forEach((n, i) => this.tone({ f: NOTE(n), t: 0.7, type: 'triangle', g: 0.14, at: i * 0.09, echo: 0.6 })),
      phone: () => [0, 0.5].forEach((at) => {
        this.tone({ f: 440, t: 0.36, g: 0.06, at, a: 0.02 });
        this.tone({ f: 480, t: 0.36, g: 0.06, at, a: 0.02 });
      }),
      bell: () => [50, 57, 62, 66].forEach((n, i) => this.tone({ f: NOTE(n), t: 2.6 - i * 0.4, g: 0.12 / (1 + i * 0.4), echo: 0.4 })),
    };
    fx[name]?.();
  }

  /** Per frame: wind follows speed, music lifts while airborne. */
  update(dt, speed, height, airborne, room = null) {
    if (!this.ok || this.ctx.state !== 'running') return;
    const n = this.ctx.currentTime;
    const k = clamp((speed - 6) / 30, 0, 1);
    this.wind.g.gain.setTargetAtTime(k * k * 0.5, n, 0.09);
    this.wind.f.frequency.setTargetAtTime(300 + k * 950, n, 0.1);
    const h = clamp(height / 70, 0, 1);
    this.amb.frequency.setTargetAtTime(room ? (room.under ? 160 : 420) : 18000, n, 0.25);
    this.out.gain.setTargetAtTime(room ? 0.34 : 0.5, n, 0.25);
    this.hum.g.gain.setTargetAtTime(0.55 - 0.32 * h, n, 0.5);
    this.air.g.gain.setTargetAtTime(0.03 + 0.09 * h, n, 0.5);
    const rain = U.uRain.value;
    this.rain.g.gain.setTargetAtTime(rain * (0.1 + 0.03 * h), n, 0.6);
    this.patter.g.gain.setTargetAtTime(rain * 0.1 * (1 - 0.7 * h), n, 0.6);
    this.lift += ((airborne ? 1 : 0) - this.lift) * Math.min(1, dt * 0.8);
    if (n > this.nextBeat + 1) this.nextBeat = n + 0.05; // tab was asleep
    while (this.nextBeat < n + 0.25) this.beat(this.nextBeat - n);
  }

  beat(at) {
    const s = this.step++;
    this.nextBeat += BEAT / 2;
    const bar = Math.floor(s / 16) % CHORDS.length;
    const i = s % 16;
    const ch = CHORDS[bar];
    const out = this.music;
    if (i === 0) {
      ch.pad.forEach((p, j) => {
        for (const det of [-0.06, 0.06]) this.tone({ f: NOTE(p + det), t: BEAT * 8.6, type: 'sawtooth', g: 0.045, at: at + j * 0.03, a: 1.4, out, lp: 520 + this.lift * 900 });
      });
    }
    if (i === 0 || i === 7 || i === 10) this.tone({ f: NOTE(ch.bass), t: BEAT * 1.8, type: 'triangle', g: 0.26, at, a: 0.02, out, lp: 420 });
    if (i % 8 === 0) this.tone({ f: 96, to: 40, t: 0.24, g: 0.34, at, out });
    if (i % 8 === 4) this.hiss({ f: 1700, to: 1100, t: 0.15, g: 0.09, at, q: 0.7, out });
    if (this.lift > 0.3) this.hiss({ f: 8200, t: 0.04, g: 0.028 * this.lift * (i % 2 ? 1 : 0.5), at, q: 1.2, out });
    if (this.lift > 0.45) {
      const n = ch.pad[(s * 3) % 4] + (i % 4 === 3 ? 24 : 12);
      this.tone({ f: NOTE(n), t: 0.24, type: 'square', g: 0.028 * this.lift, at, out, lp: 1500, echo: 0.3 });
    }
    if (Math.random() < 0.16) this.tone({ f: NOTE(SCALE[Math.floor(Math.random() * SCALE.length)] + 12), t: 1.3, type: 'sine', g: 0.05, at, out, echo: 0.8 });
  }
}
