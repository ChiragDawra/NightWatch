import { create } from 'zustand';

// Phase 1 beat list — mirrors 05_Specifications/00_Overview.md beats 1-8.
// Every system (camera, hologram, audio, interaction) reads the active beat
// from this store; nothing tracks its own local beat state.
export const BEATS = [
  'rooftop-establishing', // 1. Rooftop establishing shot, camera on character's left
  'orbit-over-shoulder', // 2. Cinematic orbit to over-the-shoulder
  'hologram-appear', // 3. Focus rack + Jarvis beep + hologram about-me appears
  'hologram-power-off', // 4. Scroll triggers CRT power-off of hologram
  'backflip-dive', // 5. Character stands, backflips, dives off building
  'first-swing', // 6. First swing (scripted) to a landing
  'await-click', // 7. Character looks at a building, waits for click
  'info-reveal', // 8. Click reveals "what this is about" info
];

export const useNarrativeStore = create((set, get) => ({
  beatIndex: 0,
  beat: BEATS[0],

  setBeat: (name) => {
    const index = BEATS.indexOf(name);
    if (index === -1) {
      console.warn(`narrativeStore: unknown beat "${name}"`);
      return;
    }
    set({ beatIndex: index, beat: name });
  },

  nextBeat: () => {
    const { beatIndex } = get();
    if (beatIndex >= BEATS.length - 1) return;
    set({ beatIndex: beatIndex + 1, beat: BEATS[beatIndex + 1] });
  },
}));
