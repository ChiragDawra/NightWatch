import { G, clamp } from './runtime.js';

// Keyboard, mouse, touch and gamepad folded into one state object. Game code
// reads `move`, `look`, `held` and `take()`; it never sees raw events.

const KEYS = {
  Space: 'jump',
  ShiftLeft: 'sprint',
  ShiftRight: 'sprint',
  KeyC: 'dive',
  ControlLeft: 'dive',
  KeyQ: 'zip',
  KeyF: 'shoot',
  KeyG: 'glide',
  KeyE: 'interact',
  Enter: 'interact',
  KeyR: 'reset',
};
const MOVE = {
  KeyW: [0, 1], ArrowUp: [0, 1],
  KeyS: [0, -1], ArrowDown: [0, -1],
  KeyA: [-1, 0], ArrowLeft: [-1, 0],
  KeyD: [1, 0], ArrowRight: [1, 0],
};
const PAD = { 0: 'jump', 1: 'dive', 2: 'interact', 3: 'zip', 4: 'glide', 5: 'shoot', 6: 'zip', 7: 'jump', 8: 'menu', 9: 'menu', 10: 'sprint' };

export class Input {
  constructor(el, hooks) {
    this.el = el;
    this.hooks = hooks;
    this.enabled = false;
    this.move = { x: 0, y: 0 };
    this.look = { x: 0, y: 0 };
    this.held = { jump: false, sprint: false, dive: false, glide: false };
    this.stick = { x: 0, y: 0 }; // written by the touch joystick
    this.lastLook = 0;
    this.point = null; // where on screen a tap landed; null means the reticle
    this.keys = new Set();
    this.pressed = new Set();
    this.padHeld = {};
    this.drag = null;
    this.locked = false;
    this.off = [];

    const on = (t, e, f, o) => {
      t.addEventListener(e, f, o);
      this.off.push(() => t.removeEventListener(e, f, o));
    };
    on(window, 'keydown', (e) => this.key(e, true));
    on(window, 'keyup', (e) => this.key(e, false));
    on(window, 'blur', () => this.clear());
    on(document, 'visibilitychange', () => document.hidden && this.clear());
    on(document, 'pointerlockchange', () => {
      this.locked = document.pointerLockElement === el;
      if (!this.locked) this.clear();
      hooks.lock?.(this.locked);
    });
    on(el, 'pointerdown', (e) => this.down(e));
    on(window, 'pointermove', (e) => this.moved(e));
    on(window, 'pointerup', (e) => this.up(e));
    on(window, 'pointercancel', (e) => this.up(e));
    on(el, 'contextmenu', (e) => e.preventDefault());
    on(window, 'wheel', (e) => hooks.wheel?.(e.deltaY), { passive: true });
  }

  dispose() {
    this.off.forEach((f) => f());
    if (this.locked) document.exitPointerLock?.();
  }

  clear() {
    this.keys.clear();
    this.pressed.clear();
    for (const k in this.held) this.held[k] = false;
    this.stick.x = this.stick.y = 0;
    this.drag = null;
  }

  /** Drop pointer lock and any held keys, e.g. when a panel opens. */
  free() {
    this.clear();
    if (this.locked) document.exitPointerLock?.();
  }

  lock() {
    if (G.coarse || this.locked || !this.el.requestPointerLock) return;
    // refusal is fine: drag-to-look keeps working
    try {
      this.el.requestPointerLock()?.catch?.(() => {});
    } catch {
      /* not allowed in this context */
    }
  }

  press(name, on = true) {
    if (name in this.held) this.held[name] = on;
    if (on) this.pressed.add(name);
  }

  /** True once per press. */
  take(name) {
    return this.pressed.delete(name);
  }

  key(e, on) {
    const tag = e.target?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    if (on && !e.repeat && this.hooks.key?.(e.code, e)) {
      e.preventDefault();
      return;
    }
    if (!this.enabled) return;
    if (MOVE[e.code]) {
      if (on) this.keys.add(e.code);
      else this.keys.delete(e.code);
      if (e.code.startsWith('Arrow')) e.preventDefault();
    }
    const a = KEYS[e.code];
    // a focused button keeps its own Space and Enter
    if (!a || (tag === 'BUTTON' && (e.code === 'Space' || e.code === 'Enter')) || tag === 'A') return;
    if (e.code === 'Space') e.preventDefault();
    if (e.repeat) return;
    this.point = null;
    this.press(a, on);
  }

  down(e) {
    if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
    if (e.pointerType === 'mouse') {
      if (this.locked) {
        if (e.button === 0 && !this.hooks.click?.()) {
          this.point = null;
          this.press('shoot');
        }
        if (e.button === 2) this.press('zip');
        return;
      }
      if (this.enabled) this.lock();
    }
    if (!this.drag) this.drag = { id: e.pointerId, x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, t: performance.now() };
  }

  moved(e) {
    if (this.locked) {
      // some browsers report a huge jump on the first locked event
      if (Math.abs(e.movementX) > 250 || Math.abs(e.movementY) > 250) return;
      this.turn(e.movementX * 0.0022, e.movementY * 0.0022);
    } else if (this.drag?.id === e.pointerId) {
      const k = e.pointerType === 'mouse' ? 0.0038 : 0.0058;
      this.turn((e.clientX - this.drag.x) * k, (e.clientY - this.drag.y) * k);
      this.drag.x = e.clientX;
      this.drag.y = e.clientY;
    }
  }

  up(e) {
    const d = this.drag;
    if (d?.id !== e.pointerId) return;
    this.drag = null;
    if (e.type === 'pointerup' && Math.hypot(e.clientX - d.sx, e.clientY - d.sy) < 9 && performance.now() - d.t < 350 && !this.hooks.click?.(e) && this.enabled) {
      this.point = [(e.clientX / window.innerWidth) * 2 - 1, 1 - (e.clientY / window.innerHeight) * 2];
      this.press('shoot');
    }
  }

  turn(x, y) {
    this.look.x += x;
    this.look.y += y;
    this.lastLook = performance.now();
  }

  /** Once per frame: merge digital keys, joystick and gamepad. */
  poll(dt) {
    let x = this.stick.x, y = this.stick.y;
    for (const k of this.keys) {
      x += MOVE[k][0];
      y += MOVE[k][1];
    }
    const pad = navigator.getGamepads?.().find?.((p) => p && p.connected && p.mapping === 'standard');
    if (pad) {
      const dz = (v) => (Math.abs(v) < 0.16 ? 0 : v);
      x += dz(pad.axes[0]);
      y -= dz(pad.axes[1]);
      const lx = dz(pad.axes[2]), ly = dz(pad.axes[3]);
      if (lx || ly) this.turn(lx * Math.abs(lx) * 3.2 * dt, ly * Math.abs(ly) * 2.4 * dt);
      const now = {};
      for (const i in PAD) if (pad.buttons[i]?.pressed) now[PAD[i]] = true;
      for (const a of new Set([...Object.keys(now), ...Object.keys(this.padHeld)])) {
        if (Boolean(now[a]) !== Boolean(this.padHeld[a])) {
          if (a === 'menu') now[a] && this.hooks.key?.('Tab');
          else if (this.enabled) this.press(a, Boolean(now[a]));
          else if (now[a]) this.hooks.key?.(a === 'dive' ? 'Escape' : 'Space');
        }
      }
      this.padHeld = now;
    }
    const l = Math.hypot(x, y);
    const k = l > 1 ? 1 / l : 1;
    this.move.x = this.enabled ? clamp(x * k, -1, 1) : 0;
    this.move.y = this.enabled ? clamp(y * k, -1, 1) : 0;
  }
}
