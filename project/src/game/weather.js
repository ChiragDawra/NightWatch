import { G, U, clamp } from './runtime.js';
import { useGame } from '../store/gameStore.js';

// Weather with reasons behind it:
//   the opening     a drizzle that turns to rain as the character dives
//   free play       rain and clear spells take turns
//   past the wall   a storm, with lightning, until you come back
//   every place     the clock tower is lit and the sky stays clear
// Streets take a while to dry, so a clear spell still opens on wet asphalt.

const RAIN = 150;
const CLEAR = 120;
const SHIFT = 12; // seconds from one to the other

export class Weather {
  constructor() {
    this.kind = 'rain';
    this.left = RAIN;
    this.rain = 0.4;
    this.wet = 1;
    this.bolt = 0;
    this.next = 5;
    this.clap = 0;
  }

  /** `scene` is title, dive or play. */
  update(dt, scene, outside, finished) {
    if (scene === 'play') {
      this.left -= dt;
      if (this.left < 0) {
        this.kind = this.kind === 'rain' ? 'clear' : 'rain';
        this.left = this.kind === 'rain' ? RAIN : CLEAR;
      }
    }
    const kind = outside ? 'storm' : finished ? 'clear' : this.kind;
    const want = scene === 'title' ? 0.4 : kind === 'storm' ? 1 : kind === 'rain' ? 0.85 : 0;
    const step = dt / (outside ? 3 : SHIFT);
    this.rain += clamp(want - this.rain, -step, step);
    this.wet += this.rain > 0.15 ? dt * 0.12 : -dt * 0.012;
    this.wet = clamp(this.wet, 0.34, 1);

    this.bolt = Math.max(0, this.bolt - dt * 2.6);
    if (kind === 'storm' && (this.next -= dt) < 0) {
      this.next = 4 + Math.random() * 7;
      this.bolt = 1;
      this.clap = 0.5 + Math.random() * 1.6;
    }
    if (this.clap > 0 && (this.clap -= dt) <= 0) G.audio?.play('thunder');

    U.uRain.value = this.rain;
    U.uWet.value = this.wet;
    // two strokes per bolt; none at all for people who ask for less motion
    U.uBolt.value = G.reduced ? 0 : this.bolt * this.bolt * (Math.sin(this.bolt * 24) > -0.2 ? 0.34 : 0.05);
    const gust = kind === 'storm' ? 7 : 2.4;
    U.uWind.value.set(gust + Math.sin(G.time * 0.23) * 1.2, 1.1 + Math.sin(G.time * 0.17) * 0.8);
    if (useGame.getState().sky !== kind) useGame.setState({ sky: kind });
  }
}
