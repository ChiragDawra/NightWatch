import { useEffect, useRef } from 'react';
import { G, clamp } from '../game/runtime.js';
import { useGame } from '../store/gameStore.js';

const R = 56;

/** Left thumb: floating joystick. Right thumb: three buttons, drag to look. */
export function Touch() {
  const zip = useGame((s) => s.zip);
  const knob = useRef(null);
  const base = useRef(null);
  const id = useRef(null);
  const o = useRef([0, 0]);
  const talk = useGame((s) => Boolean(s.talk));
  useEffect(() => {
    if (!talk) return;
    // the thumbs make room for what is being said
    id.current = null;
    G.input.stick.x = G.input.stick.y = 0;
    G.input.held.sprint = false;
  }, [talk]);

  const down = (e) => {
    if (id.current !== null) return;
    id.current = e.pointerId;
    e.currentTarget.setPointerCapture(e.pointerId);
    o.current = [e.clientX, e.clientY];
    base.current.style.cssText = `opacity:1;transform:translate(${e.clientX}px,${e.clientY}px)`;
    knob.current.style.transform = '';
  };
  const move = (e) => {
    if (id.current !== e.pointerId) return;
    const dx = e.clientX - o.current[0], dy = e.clientY - o.current[1];
    const l = Math.hypot(dx, dy);
    const k = l > R ? R / l : 1;
    G.input.stick.x = clamp((dx * k) / R, -1, 1);
    G.input.stick.y = clamp((-dy * k) / R, -1, 1);
    // past the rim: sprint on the ground, dash in the air
    const far = l > R * 1.25;
    if (far !== G.input.held.sprint) G.input.press('sprint', far);
    knob.current.style.transform = `translate(${dx * k}px,${dy * k}px)`;
  };
  const up = (e) => {
    if (id.current !== e.pointerId) return;
    id.current = null;
    G.input.stick.x = G.input.stick.y = 0;
    G.input.held.sprint = false;
    base.current.style.cssText = '';
    knob.current.style.transform = '';
  };
  const hold = (name) => ({
    onPointerDown: (e) => {
      e.preventDefault();
      e.currentTarget.setPointerCapture(e.pointerId);
      G.input.press(name, true);
      navigator.vibrate?.(8);
    },
    onPointerUp: () => G.input.press(name, false),
    onPointerCancel: () => G.input.press(name, false),
    onContextMenu: (e) => e.preventDefault(),
  });
  if (talk) return null;
  return (
    <div className="touch">
      <div className="pad" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
        <div ref={base}><i ref={knob} /></div>
      </div>
      <button type="button" className="swing" {...hold('jump')}>Swing</button>
      <button type="button" className="zip" data-on={zip || undefined} {...hold('zip')}>Zip</button>
      <button type="button" className="dive" {...hold('dive')}>Dive</button>
      <button type="button" className="glide" {...hold('glide')}>Glide</button>
    </div>
  );
}
