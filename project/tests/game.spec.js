import { test, expect } from '@playwright/test';

// End-to-end checks of the city: the authored opening, the seventeen places,
// the rooms behind them, people, traffic, the subway, movement, solid street
// objects, the wall, weather, the guide app, render budgets, touch controls
// and the text edition.
// Budgets come from 02_Standards/Performance_Budgets.md.

const PLACES = {
  watch: 'What this is',
  sentinel: 'Sentinel Ops',
  exchange: 'Entity Forge',
  act: 'Second Act',
  cloud: 'Cyvora',
  institute: 'Chitkara University',
  home: 'Who lives here',
  station: 'NightWatch lines',
  p0: 'PatchProof',
  p1: 'SATAT',
  p2: 'Cyvora',
  p3: 'Second Act',
  p4: 'BodyHolics',
  p5: 'Sentinel Ops',
  arcade: 'Tech stack',
  log: 'Hackathons',
  phone: 'Contact',
};

const errors = new WeakMap();

test.beforeEach(async ({ page }) => {
  const list = [];
  errors.set(page, list);
  page.on('console', (m) => m.type() === 'error' && list.push(m.text()));
  page.on('pageerror', (e) => list.push(String(e)));
});
test.afterEach(async ({ page }) => {
  expect(errors.get(page), 'console errors').toEqual([]);
});

async function load(page, url) {
  await page.goto(url);
  await page.waitForFunction(() => window.__nightwatch?.ready === true, null, { timeout: 45_000 });
}

/** Free play on the street, facing the Watch. */
async function play(page, query = '') {
  await load(page, `/?skip=1${query}`);
  await page.waitForFunction(() => window.__nightwatch.game.getState().mode === 'play', null, { timeout: 30_000 });
}

const place = (page, x, y, z, yaw) =>
  page.evaluate(([px, py, pz, a]) => {
    const { G } = window.__nightwatch;
    G.player.place(px, py, pz, a);
    G.follow.snap(G.player);
  }, [x, y, z, yaw]);

const visit = (page, key) =>
  page.evaluate((k) => {
    const { G } = window.__nightwatch;
    const p = G.data.pois[k];
    G.player.place(p.pos[0], p.pos[1] + 0.05, p.pos[2], Math.atan2(p.look[0] - p.pos[0], p.look[2] - p.pos[2]));
    G.follow.snap(G.player);
  }, key);

const state = (page) =>
  page.evaluate(() => {
    const p = window.__nightwatch.G.player;
    return { state: p.state, x: p.pos.x, y: p.pos.y, z: p.pos.z, speed: p.vel.length(), gliding: p.gliding, vy: p.vel.y };
  });

const game = (page) =>
  page.evaluate(() => {
    const { panel, menu, near, visited, finds, signal, sky, sector, track, run } = window.__nightwatch.game.getState();
    return { panel, menu, near, visited, finds, signal, sky, sector, track, run };
  });

/** Pavement in front of a tall building's south face. */
const facade = (page) =>
  page.evaluate(() => {
    const { G } = window.__nightwatch;
    // the south face of a tall building with open pavement in front of it
    const b = G.world.buildings
      .filter((k) => k.y0 < 1 && k.y1 > 40 && Math.abs(k.x0) < 150 && Math.abs(k.z1) < 150)
      .find((k) => !G.world.ray({ x: (k.x0 + k.x1) / 2, y: 1.2, z: k.z1 + 9 }, { x: 0, y: 0, z: -1 }, 8.4));
    return { x: (b.x0 + b.x1) / 2, z: b.z1 + 6 };
  });

test('the opening runs from the title to the street', async ({ page }) => {
  test.setTimeout(100_000);
  await load(page, '/');
  await expect(page.getByRole('heading', { name: 'NightWatch' })).toBeVisible({ timeout: 20_000 });
  await page.screenshot({ path: 'test-results/game-title.png' });
  await page.locator('#start').click();

  const prompt = page.locator('.intro .prompt');
  await expect(prompt).toBeVisible({ timeout: 25_000 });
  await page.screenshot({ path: 'test-results/game-hologram.png' });
  await prompt.click();

  // backflip, dive, swing and landing play without input
  await expect.poll(async () => (await game(page)).near, { timeout: 40_000 }).toBe('watch');
  await page.keyboard.press('e');
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.locator('.status')).toBeVisible();
  expect(await page.evaluate(() => window.__nightwatch.game.getState().mode)).toBe('play');
});

test('every place opens with E and closes with Escape', async ({ page }) => {
  test.setTimeout(150_000);
  await play(page);
  for (const [key, text] of Object.entries(PLACES)) {
    await visit(page, key);
    await expect.poll(async () => (await game(page)).near, { message: key }).toBe(key);
    await expect(page.locator('#interact'), key).toBeVisible();
    await page.keyboard.press('e');
    const panel = page.getByRole('dialog');
    await expect(panel, key).toBeVisible();
    expect((await game(page)).panel).toBe(key);
    await expect(panel, key).toContainText(text);
    await page.waitForTimeout(1200);
    await page.screenshot({ path: `test-results/game-${key}.png` });
    const at = await state(page);
    await page.keyboard.press('Escape');
    await expect(panel, key).toBeHidden();
    // back in the game, exactly where one stood
    const now = await state(page);
    expect(Math.hypot(now.x - at.x, now.z - at.z), key).toBeLessThan(0.05);
  }
  await expect(page.locator('.status')).toContainText('17/17');
});

test('exhibits inside the buildings open, and tabs move between them', async ({ page }) => {
  test.setTimeout(120_000);
  await play(page);
  const rooms = await page.evaluate(() => Object.entries(window.__nightwatch.G.data.inside).map(([key, r]) => ({ key, uses: r.uses, door: r.doors?.[0]?.p })));
  expect(rooms).toHaveLength(8);
  for (const { key, uses } of rooms) {
    for (const u of uses) {
      await page.evaluate(([x, y, z]) => window.__nightwatch.G.player.place(x, y + 0.1, z, 0), u.p);
      await expect.poll(() => page.evaluate(() => window.__nightwatch.game.getState().spot), { message: `${key} ${u.k}` }).toBe(u.k);
      await page.keyboard.press('e');
      await expect.poll(async () => (await game(page)).panel, { message: `${key} ${u.k}` }).toBe(key);
      await page.keyboard.press('Escape');
      await expect(page.getByRole('dialog')).toBeHidden();
    }
  }
  // arrow keys walk through a building's exhibits
  await visit(page, 'exchange');
  await expect.poll(async () => (await game(page)).near).toBe('exchange');
  await page.keyboard.press('e');
  const tabs = page.getByRole('dialog').getByRole('tab');
  await expect(tabs).toHaveCount(5);
  await page.keyboard.press('ArrowRight');
  await expect(tabs.nth(1)).toHaveAttribute('aria-selected', 'true');
});

test('one can walk in from the street through a real door', async ({ page }) => {
  await play(page);
  await visit(page, 'sentinel');
  await page.waitForTimeout(1500);
  await page.keyboard.down('w');
  await expect.poll(() => page.evaluate(() => window.__nightwatch.G.player.room?.key), { timeout: 10_000 }).toBe('sentinel');
  await page.keyboard.up('w');
});

test('a project with a recording plays it inside its building', async ({ page }) => {
  await page.route('**/data/media.json', (r) => r.fulfill({ json: { 'sentinel-ops': { video: 'videos/clip.mp4' } } }));
  await page.route('**/videos/clip.mp4', (r) => r.fulfill({ contentType: 'video/mp4', body: '' }));
  await play(page);
  await visit(page, 'sentinel');
  await expect.poll(async () => (await game(page)).near).toBe('sentinel');
  // hold the element still: an empty file would report itself as unplayable at once
  await page.evaluate(() => window.addEventListener('error', (e) => e.target.tagName === 'VIDEO' && e.stopImmediatePropagation(), true));
  await page.keyboard.press('e');
  await expect(page.locator('.panel video')).toHaveAttribute('src', /videos\/clip\.mp4$/);
});

test('people talk, trains run, rooftops are worth finding', async ({ page }) => {
  test.setTimeout(120_000);
  await play(page);
  const roles = await page.evaluate(() => window.__nightwatch.G.people.list.filter((o) => o.role).map((o) => ({ name: o.role.role, x: o.x, y: o.y, z: o.z, yaw: o.yaw })));
  expect(roles).toHaveLength(9);
  for (const o of roles) {
    await place(page, o.x + Math.sin(o.yaw) * 1.6, o.y + 0.1, o.z + Math.cos(o.yaw) * 1.6, o.yaw + Math.PI);
    await expect(page.locator('#use'), o.name).toContainText(new RegExp(o.name, 'i'));
    await page.keyboard.press('e');
    await expect(page.locator('#talk'), o.name).toContainText(o.name);
    await page.keyboard.press('Escape');
    await expect(page.locator('#talk'), o.name).toBeHidden();
  }
  expect((await game(page)).menu, 'Escape ends a talk, it does not open the guide').toBe(false);

  await visit(page, 'station');
  await expect.poll(async () => (await game(page)).near).toBe('station');
  await page.keyboard.press('e');
  await page.getByRole('dialog').getByRole('button', { name: /Neon Row/ }).click();
  const stop = await page.evaluate(() => window.__nightwatch.G.data.stations.find((s) => s.id === 'neon').pos);
  await expect.poll(async () => { const s = await state(page); return Math.hypot(s.x - stop[0], s.z - stop[2]); }, { timeout: 12_000 }).toBeLessThan(3);

  const roofs = await page.evaluate(() => window.__nightwatch.G.data.lookouts);
  expect(roofs).toHaveLength(7);
  for (const [i, l] of roofs.entries()) {
    await place(page, l.p[0], l.p[1] + 0.2, l.p[2], 0);
    await expect.poll(async () => (await game(page)).finds.roofs, { message: l.id }).toContain(i);
  }
});

test('traffic stops for whoever stands in the road', async ({ page }) => {
  await play(page);
  const hit = await page.evaluate(async () => {
    const { G } = window.__nightwatch;
    // stand a good stopping distance ahead of a car on a straight
    const o = G.traffic.cars.find((c) => c.m !== 'Bus' && !c.bend && c.v > 6 && c.far < 220);
    const p = G.traffic.point(o, o.car.half[0] + 14);
    G.player.place(p[0], 0.1, p[1], 0);
    G.follow.snap(G.player);
    let least = 99, knocked = false;
    const t = performance.now();
    while (performance.now() - t < 5000) {
      await new Promise(requestAnimationFrame);
      const q = G.player.pos;
      least = Math.min(least, Math.hypot(q.x - o.x, q.z - o.z) - o.car.half[0]);
      if (G.player.knocked > 0) knocked = true;
    }
    return { least, knocked, v: o.v };
  });
  expect(hit.knocked, 'run over').toBe(false);
  expect(hit.least).toBeGreaterThan(0.5);
  expect(hit.v).toBeLessThan(1);
});

test('a hologram takes shape as one walks up to it', async ({ page }) => {
  await play(page);
  const p = await page.evaluate(() => window.__nightwatch.G.data.props.find((o) => o.k === 'projector'));
  await place(page, p.p[0] + Math.sin(p.r) * 4, p.p[1] + 0.1, p.p[2] + Math.cos(p.r) * 4, p.r + Math.PI);
  await expect
    .poll(() => page.evaluate(() => {
      let o = window.__nightwatch.G.props.batch.body, open = 0;
      while (o.parent) o = o.parent;
      o.traverse((k) => k.material?.name === 'MAT_HoloPoints' && k.visible && (open = k.material.uniforms.uOpen.value));
      return open;
    }), { timeout: 8000 })
    .toBeGreaterThan(0.9);
});

test('the stride matches the ground, and a wall is climbed by hand or at a sprint', async ({ page }) => {
  await play(page);
  // a planted foot stays put: it moves far slower than the body above it
  await place(page, -3, 0.1, 80, Math.PI);
  await page.keyboard.down('w');
  await expect.poll(async () => (await state(page)).speed, { intervals: [50], timeout: 8000 }).toBeGreaterThan(8);
  const slip = await page.evaluate(() => new Promise((done) => {
    const { G } = window.__nightwatch;
    const v = G.player.pos.clone(), last = {}, seen = [];
    const until = G.time + 1.2;
    const tick = () => {
      for (const n of ['ToeL', 'ToeR']) {
        G.hero.bone[n].getWorldPosition(v);
        const o = last[n];
        if (o && o.y < 0.075 && v.y < 0.075 && G.time - o.t > 0.004) seen.push(Math.hypot(v.x - o.x, v.z - o.z) / (G.time - o.t));
        last[n] = { x: v.x, y: v.y, z: v.z, t: G.time };
      }
      if (G.time < until) requestAnimationFrame(tick);
      else done(seen.sort((a, b) => a - b)[seen.length >> 1]);
    };
    tick();
  }));
  expect(slip).toBeLessThan(2.5);
  await page.keyboard.up('w');

  // hand over hand, then Shift turns it into a run straight up
  const wall = await facade(page);
  await place(page, wall.x, 0.3, wall.z, Math.PI);
  await page.keyboard.down('w');
  const rise = () => page.evaluate(() => {
    const { player, hero } = window.__nightwatch.G;
    const hand = ['HandL', 'HandR'].map((n) => hero.bone[n].getWorldPosition(player.pos.clone()).y - player.pos.y);
    return player.state === 'wall' ? { up: player.vel.y, reach: Math.max(...hand) } : { up: 0, reach: 0 };
  });
  await expect.poll(async () => (await rise()).up, { intervals: [50], timeout: 12_000 }).toBeGreaterThan(4);
  expect((await rise()).up).toBeLessThan(6);
  await expect.poll(async () => (await rise()).reach, { intervals: [30], timeout: 4000 }).toBeGreaterThan(1.7);
  await page.keyboard.down('Shift');
  await expect.poll(async () => (await rise()).up, { intervals: [50], timeout: 4000 }).toBeGreaterThan(9);
  await page.keyboard.up('Shift');
  await page.keyboard.up('w');
});

test('climbing, swinging, dashing, gliding and slamming respond to the keyboard', async ({ page }) => {
  test.setTimeout(90_000);
  await play(page);

  // run straight at a facade: up it goes
  const wall = await facade(page);
  await place(page, wall.x, 0.3, wall.z, Math.PI);
  await page.keyboard.down('Shift');
  await page.keyboard.down('w');
  await expect.poll(async () => (await state(page)).y, { timeout: 15_000 }).toBeGreaterThan(10);
  await page.keyboard.up('w');
  await page.keyboard.up('Shift');

  // swing down the avenue
  await place(page, 2, 45, 110, Math.PI);
  await page.keyboard.down('w');
  await page.keyboard.down('Space');
  await expect.poll(async () => (await state(page)).state, { intervals: [50], timeout: 10_000 }).toBe('swing');
  await expect.poll(async () => (await state(page)).speed, { intervals: [50], timeout: 10_000 }).toBeGreaterThan(20);
  // the arm lies along the line it holds
  await expect
    .poll(() => page.evaluate(() => {
      const { G } = window.__nightwatch;
      const { hand, to, on } = G.tether;
      if (!on) return 0;
      const a = G.player.pos.clone(), b = a.clone();
      G.hero.bone[`UpperArm${hand}`].getWorldPosition(a);
      G.hero.bone[`Hand${hand}`].getWorldPosition(b);
      return b.sub(a).normalize().dot(a.negate().add(to).normalize());
    }), { intervals: [50], timeout: 6000 })
    .toBeGreaterThan(0.97);
  await page.screenshot({ path: 'test-results/game-swing.png' });
  await page.keyboard.up('Space');
  await page.keyboard.up('w');

  // dash: a burst of ground speed
  await place(page, 0, 60, 60, Math.PI);
  await page.waitForTimeout(250);
  const before = await state(page);
  await page.keyboard.press('Shift');
  await expect.poll(async () => (await state(page)).speed, { intervals: [30], timeout: 3000 }).toBeGreaterThan(before.speed + 8);

  // glide: falls far slower than a drop
  await place(page, 0, 80, 90, Math.PI);
  await page.keyboard.down('g');
  await page.waitForTimeout(1800);
  const glide = await state(page);
  expect(glide.gliding).toBe(true);
  expect(glide.vy).toBeGreaterThan(-9);
  await page.keyboard.up('g');

  // dive into the street: the slam throws what is loose nearby
  const near = await page.evaluate(() => {
    const { G } = window.__nightwatch;
    const o = G.props.loose.find((k) => k.k !== 'ball' && k.y < 0.5 && G.world.floor(k.x + 1.8, 34, k.z, 1) < 0.5);
    G.player.place(o.c.x + 1.8, 34, o.c.z, 0);
    G.follow.snap(G.player);
    return G.props.loose.indexOf(o);
  });
  await page.keyboard.down('c');
  await expect
    .poll(() => page.evaluate((i) => {
      const o = window.__nightwatch.G.props.loose[i];
      return o.c.distanceTo(o.home);
    }, near), { intervals: [100], timeout: 8000 })
    .toBeGreaterThan(0.6);
  await page.keyboard.up('c');
});

test('street objects are solid and react', async ({ page }) => {
  test.setTimeout(90_000);
  await play(page);
  const run = async (kind) => {
    const found = await page.evaluate((k) => {
      const { G } = window.__nightwatch;
      const list = k === 'car' ? G.props.cars : G.props.poles.filter((o) => o.k === k);
      // one with a clear run-up from some side
      for (const o of list) {
        for (const [dx, dz] of [[0, 1], [1, 0], [0, -1], [-1, 0]]) {
          const reach = k === 'car' ? 9 : 7;
          const from = { x: o.x + dx * reach, y: o.y + 1, z: o.z + dz * reach };
          const hit = G.world.ray(from, { x: -dx, y: 0, z: -dz }, reach - 0.5);
          if (hit && hit.box.prop !== o) continue;
          if (Math.abs(G.world.floor(from.x, 1, from.z) - o.y) > 0.4) continue;
          if (G.world.around(from.x, from.z).some((b) => from.x > b.x0 - 1 && from.x < b.x1 + 1 && from.z > b.z0 - 1 && from.z < b.z1 + 1 && b.y1 > o.y + 0.5 && b.y0 < 2)) continue;
          G.player.place(from.x, o.y + 0.1, from.z, Math.atan2(-dx, -dz));
          G.follow.snap(G.player);
          window.__probe = { o, dx, dz };
          return true;
        }
      }
      return false;
    }, kind);
    expect(found, `a ${kind} with a run-up`).toBe(true);
    await page.waitForTimeout(1500); // the block around it may still be loading
    await page.keyboard.down('Shift');
    await page.keyboard.down('w');
    const seen = await page.evaluate(async (k) => {
      const { G } = window.__nightwatch;
      const { o } = window.__probe;
      const { dx, dz } = window.__probe;
      let through = false, sway = 0, rock = 0, high = 0, back = 0;
      const t = performance.now();
      while (performance.now() - t < 2600) {
        await new Promise(requestAnimationFrame);
        const p = G.player.pos;
        const reach = k === 'car' ? 0.4 : 0.1;
        if (Math.abs(p.x - o.x) < reach && Math.abs(p.z - o.z) < reach && p.y < o.y + 0.7) through = true;
        sway = Math.max(sway, o.sway || 0);
        rock = Math.max(rock, Math.abs(o.vt || 0) + Math.abs(o.vr || 0) + Math.abs(o.vh || 0));
        high = Math.max(high, p.y);
        back = Math.max(back, G.player.vel.x * dx + G.player.vel.z * dz);
      }
      return { through, sway, rock, high, back };
    }, kind);
    await page.keyboard.up('w');
    await page.keyboard.up('Shift');
    return seen;
  };

  const lamp = await run('lamp');
  expect(lamp.through, 'ran through a lamp post').toBe(false);
  expect(lamp.sway).toBeGreaterThan(0.01);
  expect(lamp.back, 'a hard knock throws the player back').toBeGreaterThan(1);

  const signal = await run('signal');
  expect(signal.through, 'ran through a signal post').toBe(false);

  const car = await run('car');
  expect(car.through, 'ran through a car').toBe(false);
  expect(car.high, 'sprinting vaults over it').toBeGreaterThan(1);
  await page.screenshot({ path: 'test-results/game-street.png' });

  // the roof of a bus shelter holds a landing
  const roof = await page.evaluate(() => {
    const { G } = window.__nightwatch;
    const c = G.data.colliders.find((k) => Math.abs(k[1] - 2.63) < 0.01 && Math.abs(k[4] - 2.83) < 0.01);
    G.player.place((c[0] + c[3]) / 2, 5, (c[2] + c[5]) / 2, 0);
    return c[4];
  });
  await expect.poll(async () => (await state(page)).state, { timeout: 5000 }).toBe('ground');
  expect((await state(page)).y).toBeCloseTo(roof, 1);
});

test('a line pulls a loose object in', async ({ page }) => {
  await play(page);
  const found = await page.evaluate(() => {
    const { G } = window.__nightwatch;
    const o = G.props.loose.find((k) => k.y < 0.5 && k.k !== 'ball' && [0, 1, 2, 3].some((q) => {
      const a = (q * Math.PI) / 2, x = k.c.x + Math.sin(a) * 9, z = k.c.z + Math.cos(a) * 9;
      if (G.world.ray({ x, y: 1.4, z }, { x: -Math.sin(a), y: 0, z: -Math.cos(a) }, 11)) return false;
      G.player.place(x, 0.3, z, a + Math.PI);
      return true;
    }));
    G.follow.snap(G.player);
    window.__crate = o;
    return Boolean(o);
  });
  expect(found).toBe(true);
  await page.waitForTimeout(700);
  const moved = await page.evaluate(async () => {
    const { G } = window.__nightwatch;
    const o = window.__crate;
    const from = o.c.distanceTo(G.player.pos);
    const s = o.c.clone().project(G.camera);
    G.input.point = [s.x, s.y]; // where a tap on it would land
    G.input.press('shoot');
    let near = from;
    const t = performance.now();
    while (performance.now() - t < 2500) {
      await new Promise(requestAnimationFrame);
      near = Math.min(near, o.c.distanceTo(G.player.pos));
    }
    return { from, near };
  });
  expect(moved.near).toBeLessThan(moved.from - 2);
});

test('the wall can be crossed, but not for long', async ({ page }) => {
  test.setTimeout(90_000);
  await play(page);
  const { wall, edge } = await page.evaluate(() => window.__nightwatch.G.data);

  await place(page, 40, 14, wall + 5, 0);
  await expect(page.locator('.signal')).toBeVisible();
  expect((await game(page)).finds.outside).toEqual([0]);
  await expect.poll(async () => (await game(page)).sky).toBe('storm');
  await page.waitForTimeout(1200);
  await page.screenshot({ path: 'test-results/game-outside.png' });

  // stay past the limit: sent back to the street
  await expect.poll(async () => Math.abs((await state(page)).z), { intervals: [500], timeout: 45_000 }).toBeLessThan(wall - 10);
  await expect(page.locator('.signal')).toBeHidden();

  // the outermost strip sends you back at once
  await page.waitForTimeout(600);
  await place(page, 40, 6, edge + 1, 0);
  await expect.poll(async () => Math.abs((await state(page)).z), { intervals: [100], timeout: 5000 }).toBeLessThan(wall - 10);
});

test('weather turns, and streets dry after rain', async ({ page }) => {
  await play(page);
  expect((await game(page)).sky).toBe('rain');
  await page.evaluate(() => (window.__nightwatch.G.weather.left = 0));
  await expect.poll(async () => (await game(page)).sky).toBe('clear');
  const uniform = (name) => page.evaluate((k) => window.__nightwatch.U[k].value, name);
  await expect.poll(() => uniform('uRain'), { timeout: 25_000 }).toBe(0);
  const wet = await uniform('uWet');
  await page.waitForTimeout(3000);
  expect(await uniform('uWet')).toBeLessThan(wet);
  await page.screenshot({ path: 'test-results/game-clear.png' });
});

test('the guide app maps, pins and travels', async ({ page }) => {
  await play(page);
  await expect(page.locator('.minimap')).toBeVisible();
  await page.keyboard.press('m');
  const guide = page.getByRole('dialog', { name: 'City guide' });
  await expect(guide).toBeVisible();
  await expect(guide.locator('.go-list li')).toHaveCount(17);
  await page.waitForTimeout(500);
  await page.screenshot({ path: 'test-results/game-guide.png' });

  const row = guide.locator('.go-list li', { hasText: 'Contact' });
  await row.locator('button').first().click();
  await row.getByRole('button', { name: 'Pin it' }).click();
  expect((await game(page)).track).toBe('phone');
  await guide.getByRole('tab', { name: 'Finds' }).click();
  await expect(guide).toContainText('Signal shards');
  await guide.getByRole('tab', { name: 'Controls' }).click();
  await expect(guide).toContainText('Glide');
  await guide.getByRole('tab', { name: 'Map' }).click();
  await row.getByRole('button', { name: 'Go there' }).click();
  await expect(guide).toBeHidden();
  await expect.poll(async () => (await game(page)).near).toBe('phone');
});

test('collecting a shard, using a vending machine, starting the Night Run', async ({ page }) => {
  await play(page);
  await page.evaluate(() => {
    const { G } = window.__nightwatch;
    const [x, y, z] = G.data.shards[0];
    G.player.place(x, y - 0.8, z, 0);
  });
  await expect.poll(async () => (await game(page)).finds.shards).toEqual([0]);

  await page.evaluate(() => {
    const { G } = window.__nightwatch;
    const o = G.props.vends[0];
    G.player.place(o.x + Math.sin(o.r) * 1.3, o.y + 0.1, o.z + Math.cos(o.r) * 1.3, o.r + Math.PI);
    G.follow.snap(G.player);
  });
  await expect(page.locator('#use')).toBeVisible();
  await page.keyboard.press('e');
  await expect.poll(async () => (await game(page)).finds.certs.length).toBe(1);

  await page.evaluate(() => {
    const { G } = window.__nightwatch;
    const [x, y, z] = G.data.rings[0];
    G.player.place(x, y, z + 6, Math.PI);
    G.player.vel.set(0, 3, -18);
  });
  await expect(page.locator('.run')).toContainText('of 17');
});

for (const [tier, calls, tris] of [['high', 100, 500_000], ['low', 50, 250_000]]) {
  test(`${tier} tier stays inside its render budget`, async ({ page }) => {
    test.setTimeout(150_000);
    if (tier === 'low') await page.setViewportSize({ width: 740, height: 360 });
    await play(page, `&quality=${tier}`);
    const spots = [
      [0, 0.2, 100, Math.PI], [0, 0.2, -110, 0], [0, 0.2, 0, 0.8], [-22, 63.7, 12, Math.PI], [100, 0.2, 0, -Math.PI / 2],
      [14.6, 0.2, -20, 2.4], [-121, 0.2, 60, Math.PI], [121, 0.2, 120, Math.PI], [0, 90, 150, Math.PI],
      // plaza, the avenue northward, a lobby, a roof, and in front of a hologram
      [-8, 0.3, -4, -2.4], [-4, 0.3, -80, 0], [23, 0.2, -29, Math.PI / 2], [98, 57.4, -78, Math.PI], [22, 0.3, 97.8, Math.PI / 2],
    ];
    const seen = [];
    for (const s of spots) {
      await place(page, ...s);
      await page.waitForTimeout(2200);
      // the reflections are redrawn on some frames only, so the busiest of 30 counts
      seen.push(await page.evaluate(() => new Promise((done) => {
        const w = window.__nightwatch, top = [0, 0, 0];
        let n = 0;
        const look = () => {
          top[0] = Math.max(top[0], w.drawCalls);
          top[1] = Math.max(top[1], w.triangles);
          top[2] = Math.round(w.fps);
          if (++n < 30) requestAnimationFrame(look); else done(top);
        };
        requestAnimationFrame(look);
      })));
    }
    console.log(tier, JSON.stringify(seen));
    expect(Math.max(...seen.map((s) => s[0]))).toBeLessThan(calls);
    expect(Math.max(...seen.map((s) => s[1]))).toBeLessThan(tris);
  });
}

test('everything loads from the site itself', async ({ page, baseURL }) => {
  const outside = [];
  page.on('request', (r) => {
    if (/^https?:/.test(r.url()) && !r.url().startsWith(baseURL)) outside.push(r.url());
  });
  await play(page);
  expect(outside).toEqual([]);
});

test.describe('phone', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test('touch controls move the character', async ({ page }) => {
    await play(page);
    await expect(page.getByRole('button', { name: 'Swing' })).toBeVisible();
    const before = await page.evaluate(() => window.__nightwatch.G.player.pos.toArray());
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: 90, y: 740 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: 90, y: 800 }] });
    await page.waitForTimeout(1500);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    const after = await page.evaluate(() => window.__nightwatch.G.player.pos.toArray());
    expect(Math.hypot(after[0] - before[0], after[2] - before[2])).toBeGreaterThan(1.5);
    await page.screenshot({ path: 'test-results/game-phone.png' });
  });
});

test('"Read as text" leads to the owner\'s portfolio, from the title and from the guide', async ({ page }) => {
  const site = 'https://the-grand-wanderer.vercel.app/';
  // answered here, so the check does not depend on that site being up
  await page.route(`${site}**`, (r) => r.fulfill({ contentType: 'text/html', body: '<title>portfolio</title>' }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Read as text' }).click();
  await expect(page).toHaveURL(site);
  await load(page, '/?skip=1');
  await page.waitForFunction(() => window.__nightwatch.game.getState().mode === 'play');
  await page.keyboard.press('m');
  await page.getByRole('tab', { name: 'Controls' }).click();
  await page.getByRole('link', { name: 'Read as text' }).click();
  await expect(page).toHaveURL(site);
});

test('a browser without WebGL 2 gets the whole portfolio as text', async ({ page }) => {
  await page.addInitScript(() => {
    const real = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, ...rest) {
      return /webgl/.test(type) ? null : real.call(this, type, ...rest);
    };
  });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Chirag Dawra' })).toBeVisible();
  for (const name of ['Projects', 'Tech stack', 'Hackathons', 'Contact']) {
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  }
  await expect(page.locator('canvas')).toHaveCount(0);
});
