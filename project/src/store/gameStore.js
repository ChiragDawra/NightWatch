import { create } from 'zustand';
import { FIELD_LOG, FINDS, PLACES, PLACE_KEYS, SKILLS } from '../content.js';

// UI-facing game state. Per-frame data (positions, velocities) never goes in
// here: it lives in game/runtime.js so React does not re-render every frame.

const KEY = 'nightwatch.save.v2';

function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || {};
  } catch {
    return {}; // private mode or blocked storage: play without a save
  }
}

function save(s) {
  try {
    const { visited, finds, best, muted, quality } = s;
    localStorage.setItem(KEY, JSON.stringify({ visited, finds, best, muted, quality }));
  } catch {
    /* storage unavailable: progress simply is not kept */
  }
}

// panels that page through a list; a project poster has its own corner
const count = (p) => ({ skill: SKILLS.length, log: FIELD_LOG.length })[p?.kind] || p?.shows?.length;

const blank = () => Object.fromEntries(Object.keys(FINDS).map((k) => [k, []]));
function restore(finds) {
  const out = blank();
  for (const k in out) if (Array.isArray(finds?.[k])) out[k] = finds[k].filter((n) => n >= 0 && n < FINDS[k].total);
  return out;
}

const saved = load();
let toastId = 0;

export const useGame = create((set, get) => ({
  // loading | title | cinematic | play
  mode: 'loading',
  progress: 0,
  error: null,

  panel: null, // open landmark key
  index: 0, // selected item inside the panel
  menu: false, // the guide app is open
  track: null, // place the visitor pinned in the guide app
  near: null, // landmark in reach
  spot: null, // exhibit in reach, inside a building
  use: null, // prompt for a smaller thing in reach
  who: null, // index of the person in reach who has something to say
  talk: null, // { who, line } while they are saying it
  zip: false, // reticle is on a surface the line can reach
  hologram: false,
  coach: null, // contextual control hint

  visited: Array.isArray(saved.visited) ? saved.visited.filter((k) => PLACE_KEYS.includes(k)) : [],
  finds: restore(saved.finds),
  sector: null, // part of town the player is in
  sky: 'rain', // rain | clear | storm, for the guide app
  signal: null, // seconds left outside the wall
  best: typeof saved.best === 'number' ? saved.best : null,
  run: null, // { index, total, start }
  toast: null,

  muted: Boolean(saved.muted),
  quality: saved.quality || 'auto', // auto | high | low
  autoLow: false, // auto quality has stepped down
  touch: false,

  set,
  openPanel: (key, index = 0) => {
    const visited = get().visited.includes(key) ? get().visited : [...get().visited, key];
    set({ panel: key, index: PLACES[key].index ?? index, visited, near: null, spot: null, who: null, talk: null, menu: false, track: get().track === key ? null : get().track });
    save(get());
  },
  step: (d) => {
    const n = count(PLACES[get().panel]);
    if (n) set({ index: (get().index + d + n) % n });
  },
  closePanel: () => set({ panel: null, index: 0 }),
  /** Record a discovery. Returns how many of that kind are found, or 0 if it was known. */
  find: (kind, n = 0) => {
    const { finds } = get();
    if (finds[kind].includes(n)) return 0;
    set({ finds: { ...finds, [kind]: [...finds[kind], n] } });
    save(get());
    return get().finds[kind].length;
  },
  finishRun: (time) => {
    const best = get().best === null ? time : Math.min(get().best, time);
    const record = best === time;
    set({ run: null, best });
    save(get());
    return record;
  },
  say: (title, text = '', ms = 5200) => {
    const id = ++toastId;
    set({ toast: { id, title, text } });
    setTimeout(() => get().toast?.id === id && set({ toast: null }), ms);
  },
  setMuted: (muted) => {
    set({ muted });
    save(get());
  },
  setQuality: (quality) => {
    set({ quality });
    save(get());
  },
  resetProgress: () => {
    set({ visited: [], finds: blank(), best: null, track: null });
    save(get());
  },
}));
