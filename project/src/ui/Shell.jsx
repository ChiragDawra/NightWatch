import { Component, Suspense, lazy, useEffect, useState } from 'react';
import { useGame } from '../store/gameStore.js';
import { IDENTITY, TEXT_SITE } from '../content.js';
import { TextEdition } from './TextEdition.jsx';

// three.js and the game load behind the title, so the first paint is only
// HTML, CSS and one font.
const Experience = lazy(() => import('../scene/Experience.jsx'));
const GameUi = lazy(() => import('./Hud.jsx'));

const start = (skip) => import('../scene/Experience.jsx').then((m) => m.startGame(skip));

function hasWebGL2() {
  try {
    const gl = document.createElement('canvas').getContext('webgl2');
    gl?.getExtension('WEBGL_lose_context')?.loseContext();
    return Boolean(gl);
  } catch {
    return false;
  }
}

class Guard extends Component {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(e) {
    useGame.setState({ error: e.message || 'The 3D scene failed to load.' });
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

export function Shell() {
  const [text] = useState(() => new URLSearchParams(location.search).has('text'));
  const [capable] = useState(hasWebGL2);
  const error = useGame((s) => s.error);
  const plain = text || !capable || error;

  useEffect(() => {
    document.documentElement.classList.toggle('plain', Boolean(plain));
  }, [plain]);

  if (plain) {
    const note = error
      ? 'The 3D city could not start in this browser, so here is everything it holds as a page.'
      : !capable
        ? 'This browser has no WebGL 2, so here is everything the 3D city holds as a page.'
        : null;
    return <TextEdition note={note} play={capable ? () => { location.href = location.pathname; } : null} />;
  }
  return (
    <Guard>
      <Suspense fallback={null}>
        <Experience />
      </Suspense>
      <Suspense fallback={null}>
        <GameUi />
      </Suspense>
      <Title />
    </Guard>
  );
}

function Title() {
  const mode = useGame((s) => s.mode);
  const progress = useGame((s) => s.progress);
  const muted = useGame((s) => s.muted);
  const setMuted = useGame((s) => s.setMuted);
  const ready = mode === 'title';
  const [gone, setGone] = useState(false);

  useEffect(() => {
    if (mode === 'loading' || mode === 'title') return undefined;
    const id = setTimeout(() => setGone(true), 900);
    return () => clearTimeout(id);
  }, [mode]);
  useEffect(() => {
    if (!ready) return undefined;
    const key = (e) => {
      if ((e.code === 'Enter' || e.code === 'Space') && !e.target.closest('button, a')) {
        e.preventDefault();
        start(false);
      }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, [ready]);

  if (gone) return null;
  const leaving = mode !== 'loading' && mode !== 'title';
  return (
    <main className={`title${leaving ? ' leaving' : ''}`} inert={leaving ? '' : undefined}>
      <h1>NightWatch</h1>
      <p className="who">
        The portfolio of <strong>{IDENTITY.name}</strong>, played as a game.
        <br />
        {IDENTITY.roles.join(', ')}.
      </p>
      <div className="row">
        <button type="button" className="go" disabled={!ready} onClick={() => start(false)} id="start">
          {ready ? 'Start' : `Loading ${Math.round(Math.min(99, progress))}%`}
          <i style={{ transform: `scaleX(${ready ? 1 : progress / 100})` }} />
        </button>
        <button type="button" disabled={!ready} onClick={() => start(true)}>Skip the intro</button>
        <button type="button" onClick={() => location.assign(TEXT_SITE)}>Read as text</button>
        <button type="button" aria-pressed={!muted} onClick={() => setMuted(!muted)}>{muted ? 'Sound off' : 'Sound on'}</button>
      </div>
    </main>
  );
}
