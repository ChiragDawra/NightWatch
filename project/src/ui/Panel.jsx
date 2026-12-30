import { useEffect, useRef, useState } from 'react';
import { useGame } from '../store/gameStore.js';
import { Chips, Links } from './TextEdition.jsx';
import { G, asset } from '../game/runtime.js';
import { ride, travel } from '../scene/Experience.jsx';
import { ABOUT, CERTIFICATES, EDUCATION, EXHIBITS, FIELD_LOG, IDENTITY, JOURNAL, LINKS, MILESTONES, MUSIC, PLACES, PLACE_KEYS, PROJECTS, RECORD, SKILLS, STOPS, TIMELINE, project } from '../content.js';

export function trap(e, root) {
  if (e.key !== 'Tab' || !root) return;
  const f = [...root.querySelectorAll('button:not(:disabled):not([tabindex="-1"]), a[href], select, video')];
  if (!f.length) return;
  const i = f.indexOf(document.activeElement);
  if (e.shiftKey && i <= 0) {
    e.preventDefault();
    f.at(-1).focus();
  } else if (!e.shiftKey && i === f.length - 1) {
    e.preventDefault();
    f[0].focus();
  }
}

/** The hologram that opens at a landmark. Collapses like a tube on close. */
export function Panel() {
  const key = useGame((s) => s.panel);
  const index = useGame((s) => s.index);
  const step = useGame((s) => s.step);
  const ref = useRef(null);
  const [off, setOff] = useState(false);

  useEffect(() => {
    ref.current?.focus({ preventScroll: true });
  }, []);
  useEffect(() => {
    ref.current?.querySelector('.scroll')?.scrollTo(0, 0);
  }, [key, index]);

  const close = () => {
    if (off) return;
    setOff(true);
    G.audio?.play('crt');
    setTimeout(() => useGame.getState().closePanel(), G.reduced ? 0 : 260);
  };
  const go = (d) => {
    G.audio?.play('tick');
    step(d);
  };

  const { kind, shows } = PLACES[key];
  const list = { skill: SKILLS, log: FIELD_LOG }[kind]; // these page through a list
  const item = kind === 'project' ? PROJECTS[index] : shows ? shows[index] : list?.[index];
  const Body = { project: Project, skill: Skill, log: Log, phone: Phone, building: Exhibit }[kind];
  return (
    <section className={`panel${off ? ' off' : ''}`} ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={`${PLACES[key].title}: ${PLACES[key].label}`} onKeyDown={(e) => trap(e, ref.current)}>
      <header>
        <p>{PLACES[key].title}{(list || kind === 'phone') && <span>{PLACES[key].label}</span>}</p>
        <button type="button" onClick={close} id="close">Close <kbd>Esc</kbd></button>
      </header>
      {shows?.length > 1 && <Tabs shows={shows} index={index} />}
      <div className="scroll" id="show" role={shows?.length > 1 ? 'tabpanel' : undefined}>
        <Body item={item} place={key} />
      </div>
      {list && (
        <nav aria-label="Entries">
          <button type="button" onClick={() => go(-1)} aria-label="Previous">Prev</button>
          <ol>
            {list.map((x, i) => (
              <li key={x.id}>
                <button type="button" aria-label={x.name} aria-current={i === index || undefined} onClick={() => { G.audio?.play('tick'); useGame.setState({ index: i }); }} />
              </li>
            ))}
          </ol>
          <button type="button" onClick={() => go(1)} aria-label="Next">Next</button>
        </nav>
      )}
      <Next here={key} close={close} />
    </section>
  );
}

const nameOf = (show) => (show.startsWith('video:') ? project(show.slice(6)).name : EXHIBITS[show].title);

/** What stands in this building. Arrow keys move along, as on any tab list. */
function Tabs({ shows, index }) {
  const ref = useRef(null);
  useEffect(() => {
    ref.current?.children[index]?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [index]);
  return (
    <div className="tabs" role="tablist" aria-label="Exhibits" ref={ref}>
      {shows.map((k, i) => (
        <button key={k} type="button" role="tab" aria-selected={i === index} aria-controls="show" tabIndex={i === index ? 0 : -1} onClick={() => { G.audio?.play('tick'); useGame.setState({ index: i }); }}>
          {nameOf(k)}
        </button>
      ))}
    </div>
  );
}

/** One exhibit of a building. The display itself is in the room, beside this. */
function Exhibit({ item, place }) {
  if (item.startsWith('video:')) return <Project item={project(item.slice(6))} film />;
  const Page = PAGES[item];
  const { title, text, note } = EXHIBITS[item];
  if (item === 'watch') return <Watch />;
  const work = PLACES[place].shows.filter((k) => k.startsWith('video:'));
  return (
    <>
      <h2>{title}</h2>
      {text && <p>{text}</p>}
      {Page && <Page />}
      {note && <p className="aside">{note}</p>}
      {!Page && work.map((k) => {
        const p = project(k.slice(6));
        return (
          <section key={k} className="work">
            <h3>{p.name}</h3>
            <p>{p.sub}. <b>{p.metric}</b> {p.metricLabel}.</p>
            <Links links={p.links} />
          </section>
        );
      })}
    </>
  );
}

const Rows = ({ list }) => (
  <ul className="rows">
    {list.map(([a, b, c]) => (
      <li key={a + b}>
        <b>{a}</b>
        <span>{c ? <><em>{b}</em> {c}</> : b}</span>
      </li>
    ))}
  </ul>
);

const PAGES = {
  wins: () => <Rows list={RECORD.map((r) => [r.metric, r.name, r.text])} />,
  metrics: () => <Rows list={MILESTONES.map((r) => [r.metric, r.name, r.text])} />,
  certs: () => <ul className="points">{CERTIFICATES.map((c) => <li key={c}>{c}</li>)}</ul>,
  timeline: () => <Rows list={TIMELINE} />,
  journal: () => <Rows list={JOURNAL} />,
  music: () => (
    <>
      <Chips items={MUSIC.kinds} />
      <h3>On repeat</h3>
      <ul className="points">{MUSIC.artists.map((a) => <li key={a}>{a}</li>)}</ul>
    </>
  ),
  about: () => (
    <>
      <p className="sub">{IDENTITY.name}. {IDENTITY.roles.join(', ')}</p>
      <p>{IDENTITY.tagline}</p>
      <p>{IDENTITY.status}. Based in {IDENTITY.base}, studying {EDUCATION.degree} at {EDUCATION.school}.</p>
      <Chips items={IDENTITY.disciplines} />
      <Links links={LINKS} />
    </>
  ),
  school: () => (
    <>
      <p className="metric small"><b>{EDUCATION.school}</b></p>
      <p>{EDUCATION.degree}, {EDUCATION.years}. {EDUCATION.role}.</p>
      <Chips items={EDUCATION.courses} />
      <h3>What I work with</h3>
      <Rows list={SKILLS.map((s) => [s.name, s.tools.join(', ')])} />
      <h3>Certificates</h3>
      <ul className="points">{CERTIFICATES.map((c) => <li key={c}>{c}</li>)}</ul>
    </>
  ),
  lines: () => {
    const { x, z } = G.player.pos;
    return (
      <ul className="stops">
        {G.data.stations.map((s) => (
          <li key={s.id}>
            <button type="button" onClick={() => ride(s.id)}>
              <b>{STOPS[s.id]}</b>
              <span>{Math.round(Math.hypot(s.pos[0] - x, s.pos[2] - z))} m</span>
            </button>
          </li>
        ))}
      </ul>
    );
  },
};

/** The recording of a project, when public/data/media.json names one. */
function Film({ id, name }) {
  const m = G.media[id];
  const [bad, setBad] = useState(false);
  useEffect(() => () => G.audio?.duck(false), [id]);
  if (!m?.video || bad) {
    // visitors see nothing; whoever runs the project locally sees what to do
    return import.meta.env.DEV ? <p className="aside">{bad ? `Could not play public/${m.video}.` : `No recording yet. Put one in public/videos and name it under "${id}" in public/data/media.json.`}</p> : null;
  }
  return (
    <video key={id} src={asset(m.video)} poster={m.poster ? asset(m.poster) : undefined} controls playsInline autoPlay={!G.reduced} preload="metadata" aria-label={`${name}, recorded demonstration`} onPlay={(e) => G.audio?.duck(!e.target.muted)} onPause={() => G.audio?.duck(false)} onError={() => setBad(true)}>
      {m.captions && <track kind="captions" src={asset(m.captions)} srcLang="en" label="English" default />}
    </video>
  );
}

/** Where to go from here, so no panel is a dead end. */
function Next({ here, close }) {
  const visited = useGame((s) => s.visited);
  const next = PLACE_KEYS.find((k) => k !== here && !visited.includes(k));
  if (!next) return null;
  const a = G.data.pois[here].pos, b = G.data.pois[next].pos;
  return (
    <footer>
      <p><b>{PLACES[next].label}</b> {Math.round(Math.hypot(a[0] - b[0], a[2] - b[2]))} m away</p>
      <button type="button" onClick={() => { useGame.setState({ track: next }); close(); }}>Pin it</button>
      <button type="button" onClick={() => travel(next)}>Go there</button>
    </footer>
  );
}

function Watch() {
  const visited = useGame((s) => s.visited);
  return (
    <>
      <h2>{ABOUT.title}</h2>
      {ABOUT.body.map((t) => <p key={t}>{t}</p>)}
      <h3>{IDENTITY.name}</h3>
      <p>{IDENTITY.tagline} {IDENTITY.status}, based in {IDENTITY.base}.</p>
      <h3>Where to swing next</h3>
      <ul className="places">
        {PLACE_KEYS.filter((k) => k !== 'watch').map((k) => (
          <li key={k} data-done={visited.includes(k) || undefined}>
            <b>{PLACES[k].label}</b>
            <span>{PLACES[k].hint}</span>
          </li>
        ))}
      </ul>
    </>
  );
}

function Project({ item, film, place }) {
  const visit = !film && PLACES[place]?.visit;
  return (
    <>
      {film && <Film id={item.id} name={item.name} />}
      <h2>{item.name}</h2>
      <p className="sub">{item.sub}</p>
      <p className="metric"><b>{item.metric}</b> {item.metricLabel}</p>
      <p>{item.body}</p>
      <ul className="points">{item.points.map((t) => <li key={t}>{t}</li>)}</ul>
      <Chips items={item.stack} />
      <Links links={item.links} />
      {visit && <p><button type="button" onClick={() => travel(visit)}>See it running in {PLACES[visit].title}</button></p>}
    </>
  );
}

function Skill({ item }) {
  return (
    <>
      <h2>{item.name}</h2>
      <p>{item.body}</p>
      <Chips items={item.tools} />
    </>
  );
}

function Log({ item }) {
  return (
    <>
      <h2>{item.name}</h2>
      <p className="sub">{item.host.includes(item.year) ? item.host : `${item.host}, ${item.year}`}</p>
      <p className="metric small"><b>{item.result}</b></p>
      <p>{item.body}</p>
      <Chips items={item.stack} />
      {item.links && <Links links={item.links} />}
    </>
  );
}

function Phone() {
  return (
    <>
      <h2>Call me</h2>
      <p>{IDENTITY.status}. Based in {IDENTITY.base}.</p>
      <ul className="contacts">
        {LINKS.map((l) => (
          <li key={l.id}>
            <a href={l.href} target="_blank" rel="noreferrer">
              <b>{l.label}</b>
              <span>{l.handle}</span>
            </a>
          </li>
        ))}
      </ul>
      <h3>Certificates</h3>
      <ul className="points">{CERTIFICATES.map((c) => <li key={c}>{c}</li>)}</ul>
    </>
  );
}
