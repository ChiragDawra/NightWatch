import { CERTIFICATES, EDUCATION, FIELD_LOG, IDENTITY, LINKS, PROJECTS, RECORD, SKILLS, TIMELINE } from '../content.js';

export const Links = ({ links }) => (
  <p className="links">
    {links.map((l) => (
      <a key={l.href} href={l.href} target="_blank" rel="noreferrer">{l.label}</a>
    ))}
  </p>
);

export const Chips = ({ items }) => (
  <ul className="chips">
    {items.map((t) => <li key={t}>{t}</li>)}
  </ul>
);

/** The whole portfolio as one page: no WebGL, no motion, any browser. */
export function TextEdition({ note, play }) {
  return (
    <div className="text">
      <header>
        <p>NightWatch</p>
        <nav aria-label="Sections">
          <a href="#projects">Projects</a>
          <a href="#stack">Tech stack</a>
          <a href="#log">Hackathons</a>
          <a href="#education">Education</a>
          <a href="#contact">Contact</a>
        </nav>
        {play && <button type="button" onClick={play}>Play the 3D version</button>}
      </header>
      <main>
        {note && <p className="note" role="status">{note}</p>}
        <h1>{IDENTITY.name}</h1>
        <p className="lead">{IDENTITY.tagline}</p>
        <p>{IDENTITY.roles.join(', ')}. {IDENTITY.status}, based in {IDENTITY.base}.</p>

        <section id="projects">
          <h2>Projects</h2>
          {PROJECTS.map((p) => (
            <article key={p.id}>
              <p className="metric"><b>{p.metric}</b> {p.metricLabel}</p>
              <div>
                <h3>{p.name}</h3>
                <p className="sub">{p.sub}</p>
                <p>{p.body}</p>
                <ul className="points">{p.points.map((t) => <li key={t}>{t}</li>)}</ul>
                <Chips items={p.stack} />
                <Links links={p.links} />
              </div>
            </article>
          ))}
        </section>

        <section id="stack">
          <h2>Tech stack</h2>
          <div className="grid">
            {SKILLS.map((s) => (
              <div key={s.id}>
                <h3>{s.name}</h3>
                <p>{s.body}</p>
                <Chips items={s.tools} />
              </div>
            ))}
          </div>
        </section>

        <section id="log">
          <h2>Hackathons</h2>
          {FIELD_LOG.map((f) => (
            <article key={f.id}>
              <p className="metric small"><b>{f.year}</b> {f.result}</p>
              <div>
                <h3>{f.name}</h3>
                <p className="sub">{f.host}</p>
                <p>{f.body}</p>
                <Chips items={f.stack} />
                {f.links && <Links links={f.links} />}
              </div>
            </article>
          ))}
          <h3>Record</h3>
          <ul className="points">{RECORD.map((r) => <li key={r.name}><b>{r.name}</b>: {r.metric}. {r.text}</li>)}</ul>
        </section>

        <section id="education">
          <h2>Education</h2>
          <h3>{EDUCATION.school}</h3>
          <p>{EDUCATION.degree}, {EDUCATION.years}. {EDUCATION.role}.</p>
          <Chips items={EDUCATION.courses} />
          <h3>Certificates</h3>
          <ul className="points">{CERTIFICATES.map((c) => <li key={c}>{c}</li>)}</ul>
          <h3>Timeline</h3>
          <ul className="points">{TIMELINE.map(([when, what]) => <li key={what}>{when}: {what}</li>)}</ul>
        </section>

        <section id="contact">
          <h2>Contact</h2>
          <ul className="contacts">
            {LINKS.map((l) => (
              <li key={l.id}>
                <a href={l.href} target="_blank" rel="noreferrer"><b>{l.label}</b><span>{l.handle}</span></a>
              </li>
            ))}
          </ul>
        </section>
      </main>
    </div>
  );
}
