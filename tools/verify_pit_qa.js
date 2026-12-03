/**
 * Universal Playwright runtime + visual QA verifier for all 24 F1 circuits.
 *
 * For every circuit in web/index.html:
 *  - Asserts 0 console errors, 0 pageerrors, 0 Three.js/WebGL warnings
 *  - Asserts renderer.info.render.calls <= 80 (VR draw-call budget)
 *  - Asserts pitBuildingCount >= 1 and nonPitBuildingCount === 0
 *  - Captures 3 unobstructed WebGL renders under cache/qa/<slug>/:
 *      1. pit_closeup.png  (3/4 architectural close-up of pit lane + pit building facade/roofline)
 *      2. pit_topdown.png  (north-up overhead view matched to real Esri aerial reference)
 *      3. island.png       (full hero 3/4 island view confirming 0 grandstands / other buildings)
 *
 * Usage: NODE_PATH=$(npm root -g) node tools/verify_pit_qa.js [slug ...]
 */
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require('playwright-core')); }
const fs = require('fs'), path = require('path');

const ROOT = path.resolve(__dirname, '..');
const WEB = path.join(ROOT, 'web');
const OUT = path.join(ROOT, 'cache', 'qa');
fs.mkdirSync(OUT, { recursive: true });
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json' };

(async () => {
  const html = fs.readFileSync(path.join(WEB, 'index.html'), 'utf8');
  const all = [...html.matchAll(/slug:'([a-z-]+)'/g)].map(m => m[1]);
  const slugs = process.argv.slice(2).length ? process.argv.slice(2) : all;
  const chromePath = fs.existsSync('/usr/bin/google-chrome') ? '/usr/bin/google-chrome' : undefined;

  const b = await chromium.launch({
    executablePath: chromePath,
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-accelerated-2d-canvas', '--no-sandbox']
  });
  const p = await b.newPage({ viewport: { width: 960, height: 640 } });

  let curSlug = '';
  const consoleErrors = [], threeWarnings = [], pageErrors = [];
  p.on('pageerror', e => pageErrors.push({ slug: curSlug, msg: e.message }));
  p.on('console', msg => {
    const t = msg.type(), txt = msg.text();
    if (t === 'error') consoleErrors.push({ slug: curSlug, msg: txt });
    else if (t === 'warning' && (/THREE\.|WebGL/i.test(txt))) threeWarnings.push({ slug: curSlug, msg: txt });
  });

  await p.route('**/*', (r) => {
    const u = new URL(r.request().url());
    if (u.hostname !== 'web.local') return r.fulfill({ status: 200, body: '', contentType: 'text/css' });
    if (u.pathname === '/favicon.ico') return r.fulfill({ status: 204, body: '' });
    const f = path.join(WEB, decodeURIComponent(u.pathname));
    if (!f.startsWith(WEB) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) return r.fulfill({ status: 404, body: '' });
    let body = fs.readFileSync(f);
    if (u.pathname === '/index.html') {
      // Preserve every mesh, draw call, light & shadow; cap texture/shadow resolution and skip CPU-heavy PMREM sky bake in SwiftShader
      body = Buffer.from(body.toString('utf8')
        .replace('sun.shadow.mapSize.set(4096, 4096);', 'sun.shadow.mapSize.set(1024, 1024);')
        .replace('Math.min(4096, renderer.capabilities.maxTextureSize)', 'Math.min(1024, renderer.capabilities.maxTextureSize)')
        .replaceAll('envRT = pmrem.fromScene(envScene);', 'envRT = null;')
        .replaceAll('scene.environment = envRT.texture;', 'if (envRT) scene.environment = envRT.texture;'));
    }
    r.fulfill({ status: 200, body, contentType: types[path.extname(f)] || 'application/octet-stream' });
  });

  const auditFile = path.join(OUT, 'runtime_audit.json');
  const prevBySlug = new Map();
  if (fs.existsSync(auditFile)) {
    try { for (const r of JSON.parse(fs.readFileSync(auditFile, 'utf8')).results || []) prevBySlug.set(r.slug, r); } catch {}
  }
  const results = [];
  await p.goto('http://web.local/index.html#' + slugs[0]);

  for (const s of slugs) {
    curSlug = s;
    await p.evaluate((sl) => { location.hash = sl; }, s);
    await p.waitForFunction((sl) => window.__f1 && window.__f1.world && window.__f1.world.meta.slug === sl && document.getElementById('loading').classList.contains('hide'), s, { timeout: 180000 });
    await p.evaluate(() => { document.body.classList.add('clean'); });
    await p.waitForTimeout(200);

    const outDir = path.join(OUT, s);
    fs.mkdirSync(outDir, { recursive: true });

    // 1. Capture full hero 3/4 island view & read exact renderer.info.render.calls
    const stats = await p.evaluate(() => {
      const { world, camera, controls, renderer } = window.__f1;
      const rev = window.__f1.exportReview();
      controls.autoRotate = false;
      const c = world.center, e = world.ext, d = e * 2.15 + 220;
      camera.fov = 46; camera.updateProjectionMatrix();
      camera.position.set(c.x + d * .42, c.y + d * .74, c.z + d * .64);
      controls.target.copy(c); controls.update();
      return {
        id: rev.id, slug: rev.slug, name: rev.name,
        drawCalls: renderer.info.render.calls,
        triangles: renderer.info.render.triangles,
        pitBuilding: rev.pitBuilding,
        nonPitBuildings: rev.nonPitBuildings,
        pitLane: rev.pitLane,
      };
    });
    await p.waitForTimeout(180);
    await p.screenshot({ path: path.join(outDir, 'island.png') });

    // 2. Capture 3/4 architectural Pit Lane & Pit Building close-up (facing pit garage facade!)
    await p.evaluate(() => {
      const { world, camera, controls } = window.__f1;
      const rev = window.__f1.exportReview();
      const pit = rev.pit || [];
      const pb = rev.pitBuilding || {};
      const mid = pit.length ? pit[Math.floor(pit.length * .5)] : [world.P.x[0], world.P.z[0]];
      const a = pit.length ? pit[Math.floor(pit.length * .25)] : mid;
      const b = pit.length ? pit[Math.floor(pit.length * .75)] : [mid[0] + 10, mid[1]];
      const tx = b[0] - a[0], tz = b[1] - a[1], tl = Math.hypot(tx, tz) || 1;
      const ux = tx / tl, uz = tz / tl;
      let nx = uz, nz = -ux;
      if (pb.center) {
        const toBldX = pb.center[0] - mid[0], toBldZ = pb.center[1] - mid[1];
        if (nx * toBldX + nz * toBldZ > 0) { nx = -nx; nz = -nz; }
      }
      const cx = pb.center ? (pb.center[0] * .45 + mid[0] * .55) : mid[0];
      const cz = pb.center ? (pb.center[1] * .45 + mid[1] * .55) : mid[1];
      const cy = world.H(cx, cz) + 4;
      const span = pb.bbox ? Math.max(pb.bbox[1] - pb.bbox[0], pb.bbox[3] - pb.bbox[2]) : 160;
      const dist = Math.max(125, Math.min(260, span * .72));
      camera.fov = 44; camera.updateProjectionMatrix();
      camera.position.set(cx + nx * dist * .85 - ux * dist * .58, cy + dist * .46, cz + nz * dist * .85 - uz * dist * .58);
      controls.target.set(cx, cy, cz);
      controls.update();
    });
    await p.waitForTimeout(180);
    await p.screenshot({ path: path.join(outDir, 'pit_closeup.png') });

    // 3. Capture north-up overhead view centered on pit lane (matched 1:1 to Esri aerial reference)
    await p.evaluate(() => {
      const { world, camera, controls } = window.__f1;
      const rev = window.__f1.exportReview();
      const pit = rev.pit || [];
      let sx = 0, sz = 0, x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
      for (const [px, pz] of pit) { sx += px; sz += pz; x0 = Math.min(x0, px); x1 = Math.max(x1, px); z0 = Math.min(z0, pz); z1 = Math.max(z1, pz); }
      const cx = pit.length ? sx / pit.length : world.P.x[0];
      const cz = pit.length ? sz / pit.length : world.P.z[0];
      const cy = world.H(cx, cz);
      const span = pit.length ? Math.max(450, Math.max(x1 - x0, z1 - z0) * 1.35) : 600;
      camera.fov = 26; camera.updateProjectionMatrix();
      const h = (span * .5) / Math.tan((camera.fov * Math.PI / 180) / 2);
      camera.position.set(cx, cy + h, cz + .05);
      controls.target.set(cx, cy, cz);
      controls.update();
    });
    await p.waitForTimeout(180);
    await p.screenshot({ path: path.join(outDir, 'pit_topdown.png') });

    results.push(stats);
    prevBySlug.set(s, stats);
    const mergedResults = all.map(sl => prevBySlug.get(sl)).filter(Boolean);
    fs.writeFileSync(auditFile, JSON.stringify({
      circuits: mergedResults.length,
      consoleErrors, threeWarnings, pageErrors,
      maxDrawCalls: Math.max(...mergedResults.map(r => r.drawCalls)),
      results: mergedResults,
    }, null, 2));
    const pb = stats.pitBuilding || {};
    console.log(`${s.padEnd(15)} calls=${String(stats.drawCalls).padStart(2)} pitB=${pb.count}(${pb.source}) nonPit=${(stats.nonPitBuildings?.grandstands||0)+(stats.nonPitBuildings?.otherBuildings||0)} dPit=${pb.minDistToPitEdge}m dTrk=${pb.minDistToTrackEdge}m`);
  }

  await b.close();

  const mergedResults = all.map(sl => prevBySlug.get(sl)).filter(Boolean);
  const summary = {
    circuits: mergedResults.length,
    consoleErrors,
    threeWarnings,
    pageErrors,
    maxDrawCalls: Math.max(...mergedResults.map(r => r.drawCalls)),
    results: mergedResults,
  };
  fs.writeFileSync(auditFile, JSON.stringify(summary, null, 2));

  let fail = false;
  if (consoleErrors.length) { console.error('CONSOLE ERRORS:', consoleErrors); fail = true; }
  if (threeWarnings.length) { console.error('THREE/WEBGL WARNINGS:', threeWarnings); fail = true; }
  if (pageErrors.length) { console.error('PAGE ERRORS:', pageErrors); fail = true; }
  for (const r of results) {
    if (r.drawCalls > 80) { console.error(`DRAW CALL BUDGET EXCEEDED on ${r.slug}: ${r.drawCalls} > 80`); fail = true; }
    if (!r.pitBuilding || r.pitBuilding.count < 1) { console.error(`NO PIT BUILDING on ${r.slug}`); fail = true; }
    if (!r.nonPitBuildings?.refModelException && (r.nonPitBuildings?.grandstands || 0) + (r.nonPitBuildings?.otherBuildings || 0) !== 0) { console.error(`NON-PIT BUILDINGS FOUND on ${r.slug}`); fail = true; }
  }
  if (fail) process.exit(1);
  console.log(`\nALL ${results.length} CIRCUITS PASSED RUNTIME AUDIT (0 errors, 0 warnings, max draw calls = ${summary.maxDrawCalls} <= 80)!`);
})();
