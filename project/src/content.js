// Every word a visitor can read, in one place. The 3D panels, the DOM panels,
// the case file and the text edition all render from here, so the game and the
// accessible version cannot drift apart.
//
// Facts come from the owner's published portfolio (TheGrandWanderer repo), the
// README of each project and the owner's resume. Nothing here is invented; to
// change the site's copy, change this file. Demo videos are configured apart
// from it, in public/data/media.json.

export const IDENTITY = {
  name: 'Chirag Dawra',
  roles: ['Full-Stack Engineer', 'AI / ML Engineer', 'Cloud & Security Builder'],
  tagline: 'I build interfaces people remember and backends that hold up under pressure.',
  base: 'Rajpura, Punjab',
  coords: '30.4849° N, 76.5946° E',
  disciplines: ['Backend', 'Cloud', 'AI / ML', 'Security'],
  status: 'Open to opportunities',
};

/** Where "Read as text" goes. The built-in text page remains for browsers that cannot run the city, and at ?text=1. */
export const TEXT_SITE = 'https://the-grand-wanderer.vercel.app';

export const LINKS = [
  { id: 'github', label: 'GitHub', handle: 'ChiragDawra', href: 'https://github.com/ChiragDawra' },
  { id: 'linkedin', label: 'LinkedIn', handle: 'chiragdawra', href: 'https://linkedin.com/in/chiragdawra' },
  { id: 'twitter', label: 'Twitter / X', handle: '@chiragdawra', href: 'https://twitter.com/chiragdawra' },
];

export const PROJECTS = [
  {
    id: 'patchproof',
    name: 'PatchProof',
    sub: 'Autonomous security-upgrade agent',
    tag: 'AI agents',
    metric: '#17',
    metricLabel: 'of 519 at Agentware 2026',
    body: 'Picks up open Dependabot alerts, applies the smallest safe upgrade, and when the new version breaks the build, an AI repair agent proposes a fix. An independent verifier runs the result in an offline Docker sandbox and checks 18 gates before one draft PR is allowed out.',
    points: ['Finalist, 17th of 519 with a score of 88.26', '18 verification gates computed outside the sandbox', 'Ships a verified patch, or explains why it abstained'],
    stack: ['TypeScript', 'Node.js', 'Docker', 'Claude / Gemini', 'GitHub API'],
    links: [{ label: 'Source', href: 'https://github.com/ChiragDawra/PatchProof' }],
  },
  {
    id: 'satat',
    name: 'SATAT',
    sub: 'Satellite industrial anomaly tracking',
    tag: 'Geospatial ML',
    metric: '0.951',
    metricLabel: 'ROC AUC, site-grouped',
    body: 'Turns NASA satellite heat detections over India into a ranked, evidence-backed list of industrial thermal sources worth investigating. Smart India Hackathon 2026 build.',
    points: ['45,498 detections ranked against 3,838 facilities', 'Found leakage that had inflated AUC to 0.99, then fixed it', 'Flask dashboard and REST API with 65 automated tests'],
    stack: ['Python', 'scikit-learn', 'Flask', 'GeoJSON'],
    links: [{ label: 'Source', href: 'https://github.com/ChiragDawra/AntriX' }],
  },
  {
    id: 'cyvora',
    name: 'Cyvora',
    sub: 'Serverless threat intelligence',
    tag: 'Cloud security',
    metric: '~$0',
    metricLabel: 'per month to run',
    body: 'An event-driven AWS pipeline that pulls public threat feeds, normalises the indicators and raises alerts when activity spikes. All of it is codified in Terraform and deployed through GitHub Actions with OIDC.',
    points: ['24,000+ threat indicators from 4 public feeds', 'z-score spike alerts over SNS', '111 automated tests'],
    stack: ['AWS', 'Terraform', 'Python', 'GitHub Actions', 'DynamoDB'],
    links: [{ label: 'Source', href: 'https://github.com/ChiragDawra/Cyvora' }],
  },
  {
    id: 'second-act',
    name: 'Second Act',
    sub: 'Career recovery for AI-displaced workers',
    tag: 'AI, full-stack',
    metric: '190+',
    metricLabel: 'automated tests',
    body: 'Maps a worker’s existing skills to the nearest growing role, pinpoints the two or three skills they are missing, and builds a reskilling path. The model only reads the resume; every score comes from code you can audit.',
    points: ['Counterfactual tests: identical extraction on rewritten resumes', 'API secured with Helmet, rate limiting and Zod', 'Web app and Expo mobile app'],
    stack: ['TypeScript', 'Express', 'PostgreSQL', 'Expo', 'Zod'],
    links: [
      { label: 'Live', href: 'https://second-act-rho.vercel.app' },
      { label: 'Source', href: 'https://github.com/ChiragDawra/Second-Act' },
    ],
  },
  {
    id: 'bodyholics',
    name: 'BodyHolics',
    sub: 'Gym management SaaS',
    tag: 'SaaS, full-stack',
    metric: '37',
    metricLabel: 'row-level security policies',
    body: 'A member PWA, an owner check-in app and an admin dashboard, all from one Next.js App Router codebase. Built for a real gym.',
    points: ['15-table PostgreSQL schema', 'Live crowd levels over Supabase Realtime', 'Installable member PWA'],
    stack: ['Next.js', 'Supabase', 'PostgreSQL', 'PWA'],
    links: [
      { label: 'Live', href: 'https://body-holics.vercel.app' },
      { label: 'Source', href: 'https://github.com/ChiragDawra/BodyHolics' },
    ],
  },
  {
    id: 'sentinel-ops',
    name: 'Sentinel Ops',
    sub: 'Anti-UAV drone monitor',
    tag: 'Computer vision',
    metric: '99.8%',
    metricLabel: 'mAP@50 on validation',
    body: 'Real-time drone detection and classification with a fine-tuned YOLOv8 detector, streaming to a live operator dashboard over WebSockets.',
    points: ['Curated dataset and calibrated confidence thresholds', 'YOLOv8 and OpenCV inference pipeline', 'React operator dashboard'],
    stack: ['YOLOv8', 'Python', 'OpenCV', 'React'],
    links: [
      { label: 'Live', href: 'https://sentinel-ops-fawn.vercel.app' },
      { label: 'Source', href: 'https://github.com/ChiragDawra/sentinel-ops' },
    ],
  },
  {
    id: 'entity-forge',
    name: 'Entity Forge',
    sub: 'Business entity resolution at scale',
    tag: 'Applied ML',
    metric: '0.991',
    metricLabel: 'retrieval recall, US records',
    body: 'Finds every listing of the same business across three messy sources. Built for the Amazon ML Challenge 2026, where the target is macro F0.5: a wrong match costs more than a missed one. The full scoring run is still ahead.',
    points: ['Recall 0.991 (US) and 0.985 (India) at about 100 candidates per record', 'Matching on names alone found only 0.54 in India, so retrieval runs on several channels', 'Two-stage LightGBM, CPU only, under 2.5 GB of memory, resumable at every step'],
    stack: ['Python', 'LightGBM', 'Sparse retrieval', 'pytest'],
    links: [{ label: 'Source', href: 'https://github.com/ChiragDawra/entity-forge' }],
  },
  {
    id: 'fakeshield',
    name: 'FakeShield',
    sub: 'Deepfake and misinformation check, at the point of sharing',
    tag: 'Trust and safety',
    metric: '<10 ms',
    metricLabel: 'for an image it has seen before',
    body: 'A Chrome extension that asks an async FastAPI backend about an image or a claim before you pass it on, and answers with a verdict, a confidence and its reasons. The pipeline is real; the image model in the public build is still a stand-in, and the README says so.',
    points: ['Perceptual hashes in Redis, so a repeated image is answered from cache', 'Verdicts of Real, Suspicious or Fake, always with reasons', 'Manifest V3 extension, FastAPI and Redis, all in Docker'],
    stack: ['Python', 'FastAPI', 'Redis', 'Docker', 'Chrome extension'],
    links: [{ label: 'Source', href: 'https://github.com/ChiragDawra/FakeShield' }],
  },
];

// Projects 0 to 5 are pasted up on street corners and run on the advert screens.
export const POSTED = PROJECTS.slice(0, 6);
export const project = (id) => PROJECTS.find((p) => p.id === id);

export const SKILLS = [
  { id: 'ai', name: 'AI / ML', body: 'Computer vision, anomaly ranking and verifiable LLM pipelines, shipped and not just studied: Sentinel Ops’ YOLOv8 detector, SATAT’s 0.951 ROC AUC ranking, PatchProof’s repair agent.', tools: ['YOLOv8', 'scikit-learn', 'OpenCV', 'Claude / Gemini'] },
  { id: 'backend', name: 'Backend & APIs', body: 'Typed, tested services: Express, FastAPI and Flask APIs on PostgreSQL and MongoDB, including Second Act’s 190+ tests.', tools: ['Express', 'FastAPI', 'Flask', 'PostgreSQL', 'MongoDB'] },
  { id: 'frontend', name: 'Frontend', body: 'Component-driven interfaces with intentional motion. The 3D city of NightWatch is one of them.', tools: ['React', 'Next.js', 'three.js', 'TypeScript'] },
  { id: 'security', name: 'Security', body: 'Validated inputs, row-level security and least-privilege APIs by default, plus an agent that ships security upgrades only after proving them.', tools: ['RLS', 'OIDC', 'Zod', 'Docker sandboxes'] },
  { id: 'mobile', name: 'Mobile', body: 'Native iOS with SwiftUI and HealthKit, and cross-platform Expo apps that ship to phones from the same TypeScript as the web.', tools: ['SwiftUI', 'HealthKit', 'Expo'] },
  { id: 'infra', name: 'Infra & Deploy', body: 'Serverless AWS in Terraform, GitHub Actions CI/CD with OIDC, Docker sandboxes, and Vercel and Render deploys.', tools: ['AWS', 'Terraform', 'GitHub Actions', 'Docker'] },
];

export const FIELD_LOG = [
  { id: 'verdict', name: 'Verdict', host: 'Chitkara University', year: '2025', result: 'Shipped and demoed', body: '36 hours with a team that had never worked together before. Most of the first night went on agreeing what the thing actually was.', stack: ['Next.js', 'Python', 'PostgreSQL'] },
  { id: 'sathack', name: 'SatHack', host: 'Thapar Institute', year: '2025', result: 'Shipped and demoed', body: 'Satellite data on one side, a 24-hour deadline on the other. The build that taught me to cut scope early rather than at hour twenty.', stack: ['Python', 'FastAPI', 'React'] },
  { id: 'sih', name: 'Smart India Hackathon', host: 'SIH 2026', year: '2026', result: 'Built and deployed', body: 'SATAT: forty-five thousand satellite hotspots and the question of which ones are actually industry. The best day was the one I found the leakage that had been flattering my AUC.', stack: ['Python', 'scikit-learn', 'Flask'] },
  { id: 'hackshift', name: 'HackShift', host: 'E-Cell, IIIT Delhi', year: '2026', result: 'Shipped and live', body: 'Second Act, also taken to SAP Hackfest 2026. The model only reads the resume; every score comes from code you can audit.', stack: ['TypeScript', 'Express', 'Expo'] },
  { id: 'nasa', name: 'NASA Space Apps', host: 'Team VoidShifters', year: '2026', result: 'Shipped and live', body: 'Crew Health Check: a daily self-check for astronauts that compares each reading with that person’s own in-flight normal, and says plainly when a model is only estimating.', stack: ['TypeScript', 'Vite', 'NASA DONKI'], links: [{ label: 'Live', href: 'https://crew-health-chi.vercel.app' }] },
  { id: 'agentware', name: 'Agentware', host: 'Developer Workflow track', year: '2026', result: 'Finalist, 17th of 519', body: 'PatchProof, with Parth and Shivraj: an agent that fixes the security upgrades that break your build, and a verifier that refuses to publish anything it cannot prove.', stack: ['TypeScript', 'Docker', 'GitHub API'] },
];

export const CERTIFICATES = [
  'Advanced Agentic AI Systems, FutureSkills Prime (2026)',
  'Cybersecurity Fluency 101, FutureSkills Prime (2026)',
  'SwiftUI Developer Bootcamp (2026)',
  'Build Real World AI Applications with Gemini & Imagen, Google Cloud',
  'Prompt Design in Vertex AI, Google Cloud',
  'Introduction to Docker & Kubernetes, Google Cloud',
  'Machine Learning Crash Course, Google',
];

export const EDUCATION = {
  school: 'Chitkara University',
  degree: 'B.E. Computer Science',
  years: 'August 2024 to May 2028 (expected)',
  courses: ['Data structures and algorithms', 'Object-oriented programming', 'Operating systems', 'Database systems'],
  role: 'Event Coordinator, Meridian (January to March 2025)',
};

// The four halls of the Legacy Tower.
export const RECORD = [
  { metric: '17th of 519', name: 'Agentware 2026', text: 'PatchProof, Developer Workflow track. Finalist, score 88.26.' },
  { metric: '45,498 detections', name: 'Smart India Hackathon 2026', text: 'SATAT, satellite heat ranked into places worth checking.' },
  { metric: 'Two events, one build', name: 'HackShift and SAP Hackfest 2026', text: 'Second Act, now live on the web and as a mobile app.' },
  { metric: 'Shipped and live', name: 'NASA Space Apps 2026', text: 'Crew Health Check, with Team VoidShifters.' },
  { metric: '24 hours', name: 'SatHack 2025', text: 'Thapar Institute. Shipped and demoed.' },
  { metric: '36 hours', name: 'Verdict 2025', text: 'Chitkara University. Shipped and demoed.' },
];
export const MILESTONES = [
  { metric: '99.8%', name: 'Sentinel Ops', text: 'mAP@50 on the validation set' },
  { metric: '0.951', name: 'SATAT', text: 'ROC AUC, grouped by site' },
  { metric: '0.991', name: 'Entity Forge', text: 'retrieval recall, US records' },
  { metric: '24,000+', name: 'Cyvora', text: 'threat indicators from 4 feeds' },
  { metric: '190+', name: 'Second Act', text: 'automated tests' },
  { metric: '37', name: 'BodyHolics', text: 'row-level security policies' },
  { metric: '18', name: 'PatchProof', text: 'gates before one PR goes out' },
  { metric: '~$0', name: 'Cyvora', text: 'per month to run' },
];
export const TIMELINE = [
  ['2023', 'First production deploy that stayed up'],
  ['2024', 'Starts B.E. Computer Science at Chitkara University'],
  ['2025', 'Coordinates events at Meridian. Ships at SatHack and Verdict'],
  ['Jul 2026', 'Cyvora: serverless threat intelligence on AWS'],
  ['Aug 2026', 'SATAT and BodyHolics go live'],
  ['2026', 'PatchProof: 17th of 519 at Agentware'],
  ['2028', 'Degree expected in May'],
];

export const JOURNAL = [
  ['Manali', '2023', 'Where the mountains make you feel small in the best possible way.'],
  ['Goa', '2022', 'Portuguese tiles, feni at sunset, and the kind of laziness that feels earned.'],
  ['Jaipur', '2024', 'Pink walls that turn gold at 5pm.'],
  ['Mumbai', '2023', 'A city that never lets you slow down long enough to doubt yourself.'],
];
export const MUSIC = {
  kinds: ['Indie and alternative', 'Electronic and synth', 'Jazz and soul', 'Ambient and cinematic'],
  artists: ['Arctic Monkeys', 'Bon Iver', 'Tame Impala', 'Radiohead', 'Nick Drake', 'Khruangbin', 'Brian Eno', 'LCD Soundsystem'],
};

// What stands in the lobbies. Live demonstrations run in the visitor's browser
// on made-up data; `note` says so wherever that is the case.
export const EXHIBITS = {
  airspace: { title: 'Airspace table', use: 'Read the airspace table', text: 'A scale model of this city with every drone that is over it right now. Knock one down outside and it drops off the table.', note: 'Positions come straight from the game.' },
  vision: { title: 'Detection wall', use: 'Look at the detection wall', text: 'A camera feed, a background model and a tracker, running as you watch. It finds what moves, follows it and tells drones from birds by how they fly.', note: 'Synthetic camera and plain frame differencing in your browser. Sentinel Ops itself uses a fine-tuned YOLOv8 model.' },
  match: { title: 'Matching bench', use: 'Try the matching bench', text: 'Company names are lowercased, stripped of legal suffixes and cut into three-letter pieces. The share of common pieces is the score.', note: 'Made-up names, real arithmetic. Entity Forge adds addresses, phones and a trained model on top.' },
  pipeline: { title: 'Data pipeline', use: 'Follow the pipeline', text: 'From millions of possible pairs to one decision per record. Each stage throws away what the next one should not have to look at.', note: 'Stages and recall figures from the Entity Forge README.' },
  hash: { title: 'Image fingerprints', use: 'Compare fingerprints', text: 'Shrink a picture, compare neighbouring pixels, keep one bit for each. Brightness and size hardly change the bits; a different picture changes about half of them.', note: 'A difference hash computed in your browser. FakeShield uses a perceptual hash for its cache in the same way.' },
  evidence: { title: 'Resume check', use: 'Watch a resume get checked', text: 'Every skill the model claims to have read is looked up in the resume, word for word. No quote, no credit.', note: 'Made-up resume. The rule is Second Act’s: supported, claimed or missing.' },
  score: { title: 'Scoring desk', use: 'Change the person, not the score', text: 'The same evidence always gives the same score. Names, schools and gender never reach the function, so changing them changes nothing.', note: 'A small stand-in for Second Act’s scoring code, recalculated on every change.' },
  tests: { title: 'Test board', use: 'Read the test board', text: 'Second Act ships with 190+ automated tests. This board keeps running a few of the same kind, on random people, against the scoring desk across the room.', note: 'Checks really run, in your browser, against the demonstration scorer.' },
  learn: { title: 'Learning floor', use: 'Watch it learn', text: 'A small neural network starts out guessing and learns to separate two groups of points. When it is done it starts over on a new pair.', note: 'Trained from scratch in your browser, a few hundred steps a second.' },
  edges: { title: 'Edge detection', use: 'See like a camera', text: 'The first thing most vision models learn on their own is this: where one surface ends and the next begins.', note: 'Sobel filter on a drawn scene, computed in your browser.' },
  satellite: { title: 'SATAT review', use: 'Read the SATAT review', text: 'Split the data at random and the same factory lands on both sides, so the model looks brilliant. Split it by site and it has to earn its score.', note: 'Scores from the SATAT project. The dots are illustrative.' },
  school: { title: 'Education', use: 'Read the education wall', text: '' },
  flow: { title: 'Event pipeline', use: 'Follow an event', text: 'A schedule wakes a function, the function pulls four public feeds, and everything after that happens because something arrived. Nothing idles, so it costs close to nothing.', note: 'Services from the Cyvora repository. The traffic is simulated.' },
  threat: { title: 'Indicator stream', use: 'Watch the stream', text: 'Four feeds describe the same threats in four different ways. The pipeline writes them down once.', note: 'Addresses here are from ranges reserved for documentation, not real threats.' },
  anomaly: { title: 'Spike detector', use: 'Watch for a spike', text: 'Each new count is compared with the recent average. Three standard deviations above it, and an alert goes out.', note: 'Random series, real z-scores, computed as you watch.' },
  wins: { title: 'Competition record', use: 'Read the competition record', text: '' },
  metrics: { title: 'Engineering milestones', use: 'Read the milestones', text: '' },
  certs: { title: 'Certifications', use: 'Read the certificates', text: '' },
  timeline: { title: 'Career timeline', use: 'Walk the timeline', text: '' },
  about: { title: 'Who lives here', use: 'Look at the wall', text: '' },
  journal: { title: 'Travel journal', use: 'Open the journal', text: 'Places that stuck, in Chirag’s own words.' },
  music: { title: 'Record shelf', use: 'Look through the records', text: 'What plays while the code compiles.' },
  lines: { title: 'NightWatch lines', use: 'Take a train', text: 'Seven stops, one fare. Pick where to come up.' },
  watch: { title: 'What this is', use: 'Read what this is about', text: '' },
};

export const STOPS = { midtown: 'Midtown', neon: 'Neon Row', circuit: 'Circuit', institute: 'Institute', southgate: 'South Gate', oldtown: 'Old Town', depot: 'Depot' };

// Rooftops with something on them, in the order of the finds. Keys match
// `lookouts` in district.json.
export const LOOKOUTS = {
  dome: ['Institute dome', 'Classes run from August 2024 to May 2028. The view is free.'],
  garden: ['Roof garden', 'Somebody waters these. Below it: a cafe, a laundromat and a flat worth a look.'],
  radar: ['Radar deck', 'This is where the airspace table downstairs gets its picture.'],
  deck: ['Observation deck', 'The highest place in the city. Every project is somewhere below you.'],
  terrace: ['Bronze terrace', 'Second Act scores with code, not with a model, so the numbers up here never move.'],
  array: ['Antenna array', 'Entity Forge runs on a CPU, in 2.5 GB of memory. The antennas are for show.'],
  cooling: ['Cooling yard', 'Loud, for a pipeline that costs close to nothing a month.'],
};

// Twelve signal shards, one fact each.
export const SHARDS = [
  'PatchProof placed 17th of 519 at Agentware 2026, with a score of 88.26.',
  'PatchProof checks 18 gates outside the sandbox before a single PR goes out.',
  'SATAT ranks 45,498 satellite detections against 3,838 known facilities.',
  'SATAT once scored 0.99 AUC. That was leakage. Fixed, it scores an honest 0.951.',
  'Cyvora tracks 24,000+ threat indicators from 4 public feeds.',
  'Cyvora runs for close to $0 a month.',
  'Second Act ships with 190+ automated tests.',
  'BodyHolics guards 15 tables with 37 row-level security policies.',
  'Sentinel Ops reached 99.8% mAP@50 on its validation set.',
  'Crew Health Check compares astronauts with their own in-flight normal, not an average.',
  'SatHack lesson: cut scope early, not at hour twenty.',
  'Home signal: 30.4849° N, 76.5946° E. Rajpura, Punjab.',
];

// The places that hold the portfolio. Keys match `pois` in district.json. A
// building can be entered; `shows` lists what is inside, the first being what
// opens at the door. `visit` on a poster names the building of that project.
const poster = (index, hint, sector, visit) => ({ kind: 'project', index, title: 'Street poster', label: `${PROJECTS[index].name} poster`, action: `Read the ${PROJECTS[index].name} poster`, hint, sector, visit });
const building = (title, label, hint, sector, shows, action = `Look into ${title}`) => ({ kind: 'building', title, label, action, hint, sector, shows });
export const PLACES = {
  watch: building('Legacy Tower', 'Legacy Tower', 'Clock tower on the main avenue. Competitions, milestones, certificates, timeline', 'midtown', ['watch', 'wins', 'metrics', 'certs', 'timeline'], 'Read what this is about'),
  station: building('Transit Exchange', 'Transit Exchange', 'Subway entrance on the plaza. Trains to every district', 'midtown', ['lines'], 'Take a train'),
  exchange: building('Innovation Exchange', 'Innovation Exchange', 'Concrete and glass, two blocks north-east. Entity Forge and FakeShield', 'circuit', ['video:entity-forge', 'match', 'pipeline', 'video:fakeshield', 'hash']),
  sentinel: building('Sentinel Tower', 'Sentinel Tower', 'Blue glass, south on the avenue. Sentinel Ops', 'south', ['video:sentinel-ops', 'airspace', 'vision']),
  act: building('Second Act Tower', 'Second Act Tower', 'Bronze glass, one block east of the plaza. Second Act', 'midtown', ['video:second-act', 'evidence', 'score', 'tests']),
  institute: building('Research Institute', 'Research Institute', 'Columns and a dome on the west side. Education, skills, SATAT', 'midtown', ['school', 'learn', 'edges', 'satellite']),
  cloud: building('Cloud Infrastructure Center', 'Cloud Center', 'Windowless block by the east wall. Cyvora', 'circuit', ['video:cyvora', 'flow', 'threat', 'anomaly']),
  home: building('Residential Block', 'Home', 'Red brick with fire escapes, west of the plaza. About Chirag', 'midtown', ['about', 'journal', 'music'], 'See who lives here'),
  p0: poster(0, 'Hoarding on the avenue, north of the clock tower', 'neon'),
  p5: poster(5, 'Hoarding on the avenue, south of the clock tower', 'south', 'sentinel'),
  arcade: { kind: 'skill', title: 'Arcade', label: 'Tech stack', action: 'Pick a cartridge', hint: 'Under the pink ARCADE sign', sector: 'depot' },
  p2: poster(2, 'Corner by the server halls', 'circuit', 'cloud'),
  p1: poster(1, 'Corner under the elevated line', 'old'),
  log: { kind: 'log', title: 'Newsstand', label: 'Hackathons', action: 'Read the field log', hint: 'Far corner of Old Town', sector: 'old' },
  p3: poster(3, 'Corner behind the Night Market', 'market', 'act'),
  p4: poster(4, 'Corner by the depot yard', 'depot'),
  phone: { kind: 'phone', title: 'Phone booth', label: 'Contact', action: 'Pick up the phone', hint: 'North side of Neon Row', sector: 'neon' },
};

export const PLACE_KEYS = Object.keys(PLACES);

// What the projectors on the pavement throw into the air, by building. `shape`
// is a figure in scene/StreetTech.jsx; the numbers are those of PROJECTS.
const holo = (id, shape) => {
  const p = PROJECTS.find((q) => q.id === id);
  return { name: p.name, figure: p.metric, note: p.metricLabel, shape };
};
export const HOLOS = {
  sentinel: holo('sentinel-ops', 'drone'),
  exchange: holo('entity-forge', 'match'),
  cloud: { name: 'Cyvora', figure: '24,000+', note: 'threat indicators from 4 feeds', shape: 'cloud' },
  act: holo('second-act', 'steps'),
  institute: holo('satat', 'globe'),
  watch: { name: 'Agentware 2026', figure: '17th of 519', note: 'PatchProof, score 88.26', shape: 'medal' },
};

// Things to find that are not on the main route. `total` drives the guide app.
export const FINDS = {
  shards: { label: 'Signal shards', total: 12, hint: 'Amber, floating over streets and roofs. Each one holds a fact.' },
  certs: { label: 'Certificates', total: 7, hint: 'Vending machines on quiet corners. Hit one, or use it.' },
  drones: { label: 'Courier drones', total: 3, hint: 'They circle above the rooftops. A line brings one down.' },
  hoop: { label: 'Nothing but net', total: 1, hint: 'There is a ball on the Old Town court.' },
  train: { label: 'Fare dodger', total: 1, hint: 'The elevated line runs under some good ledges.' },
  roofs: { label: 'Rooftops', total: 7, hint: 'Seven roofs have something on them: a radar, a dome, a garden and more.' },
  people: { label: 'Neighbours', total: 9, hint: 'Some people in the street stop to talk. Each knows something.' },
  outside: { label: 'Past the wall', total: 1, hint: 'The city ends at a wall. It is only eleven metres high.' },
};

// Who stops to talk, in the order of the finds. `at` is x and z on the street,
// `face` the way they look (0 is south). Everything they say about the work is
// on record elsewhere in this file.
export const PEOPLE = [
  { role: 'Night guard', look: 'guard', at: [25.4, 91.2], face: -Math.PI / 2, clip: 'guard', lines: ['Quiet shift. The cameras do most of the looking in this building.', 'Sentinel Ops picks drones out of live video with YOLOv8 and OpenCV. 99.8% mAP@50 on its validation set.', 'Go in. There is a model of the city on a table, with every drone that is up right now.'] },
  { role: 'Student', look: 'student', at: [-79.4, 24.6], face: Math.PI, brella: true, lines: ['Computer science at Chitkara University. Classes run from August 2024 to May 2028.', 'Chirag helped run Meridian there in early 2025, as event coordinator.', 'Everything on the walls inside is a class or a hackathon. Some of it is both.'] },
  { role: 'Researcher', look: 'coat', at: [-94.4, 24.4], face: Math.PI, brella: true, lines: ['SATAT ranked satellite detections at 0.99 AUC once. Beautiful number.', 'It was leakage. The same sites sat in training and in test.', 'Split by site it scores 0.951. That one I believe.'] },
  { role: 'Developer', look: 'bomber', at: [84.6, -68.6], face: 0, clip: 'phone', lines: ['Same company, two spellings, a million rows. That is Entity Forge.', 'Keep about a hundred candidates per record and 98.5% of the true matches survive in India, 99.1% in the US.', 'All on a CPU, in 2.5 GB of memory. No cluster to hide behind.'] },
  { role: 'Office worker', look: 'suit', at: [89.6, 21.6], face: Math.PI, brella: true, lines: ['They score resumes in there with plain code. The model reads, it does not grade.', 'Same evidence, same score. Names and schools never reach the function.', '190+ automated tests make sure it stays that way.'] },
  { role: 'Curator', look: 'elder', at: [17.2, -37.2], face: -Math.PI / 2, lines: ['Seventeenth of 519 teams, 88.26 points. Agentware 2026, on the wall behind me.', 'PatchProof opens a pull request only after 18 gates agree that it works.', 'There is a deck at the top. Highest place in the city, if you can get up there.'] },
  { role: 'Cloud technician', look: 'builder', at: [131.4, -35.6], face: -Math.PI / 2, lines: ['Hear that? Nothing. The pipeline only wakes up when something arrives.', 'Cyvora reads four public feeds and tracks 24,000+ threat indicators.', 'The bill is close to $0 a month. The building costs more.'] },
  { role: 'Street vendor', look: 'vendor', at: [-33.4, -15.0], face: 0, lines: ['Hackathon crowd. They buy at three in the morning and never sit down.', 'SatHack was 24 hours at Thapar. Verdict was 36 hours at Chitkara.', 'The newsstand in Old Town keeps the whole log.'] },
  { role: 'Courier', look: 'courier', at: [-16.4, -26.4], face: Math.PI / 2, lines: ['Fastest way across town is under it. Seven stops, take the stairs behind me.', 'Second fastest is over it. Aim at a ledge and pull.', 'Seven of those roofs have something on them. I am not telling you which.'] },
];

export const ABOUT = {
  title: 'What this is about',
  body: [
    'NightWatch is a portfolio you move through instead of scroll past. Real work is scattered across this city: eight buildings you can walk into, projects pasted up on street corners, tools in the arcade, hackathons at the newsstand.',
    'The city, the character and the light baked onto them were generated in Blender from code. It runs in your browser with no install.',
  ],
};
