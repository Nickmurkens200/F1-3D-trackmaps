// Loads circuits in the web app (headless Chromium) and saves what the app actually built
// to review/<slug>/world.json.   usage: node tools/review/dump.js [slug ...]   (no slug = all)
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require('playwright-core')); }
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '../..'), WEB = path.join(ROOT, 'web');
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json' };
(async () => {
  const html = fs.readFileSync(path.join(WEB, 'index.html'), 'utf8');
  const all = [...html.matchAll(/slug:'([a-z-]+)'/g)].map(m => m[1]);
  const slugs = process.argv.slice(2).length ? process.argv.slice(2) : all;
  const chromePath = fs.existsSync('/usr/bin/google-chrome') ? '/usr/bin/google-chrome' : undefined;
  const b = await chromium.launch({ executablePath: chromePath, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-accelerated-2d-canvas', '--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 800, height: 500 } });
  await p.route('**/*', (r) => {
    const u = new URL(r.request().url()); if (u.hostname !== 'web.local') return r.fulfill({ status: 404, body: '' });
    const f = path.join(WEB, decodeURIComponent(u.pathname));
    if (!f.startsWith(WEB) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) return r.fulfill({ status: 404, body: '' });
    let body = fs.readFileSync(f);
    if (u.pathname === '/index.html') {
      // Geometry-only dump: skip heavy 4K shadow maps, PMREM sky baking and render loop
      body = Buffer.from(body.toString('utf8')
        .replace('renderer.shadowMap.enabled = true;', 'renderer.shadowMap.enabled = false;')
        .replace('renderer.render(scene, camera);', '')
        .replace('envRT = pmrem.fromScene(envScene);', 'envRT = null;')
        .replaceAll('scene.environment = envRT.texture;', 'if (envRT) scene.environment = envRT.texture;')
        .replace('Math.min(4096, renderer.capabilities.maxTextureSize)', '512'));
    }
    r.fulfill({ status: 200, body, contentType: types[path.extname(f)] || 'application/octet-stream' });
  });
  await p.goto('http://web.local/index.html#' + slugs[0]);
  for (const s of slugs) {
    await p.evaluate((s) => { location.hash = s; }, s);
    await p.waitForFunction((s) => window.__f1 && window.__f1.world && window.__f1.world.meta.slug === s && document.getElementById('loading').classList.contains('hide'), s, { timeout: 300000 });
    const data = await p.evaluate(() => window.__f1.exportReview());
    const out = path.join(ROOT, 'review', s); fs.mkdirSync(out, { recursive: true });
    fs.writeFileSync(path.join(out, 'world.json'), JSON.stringify(data));
    console.log('dumped', s, data.id, 'n=' + data.n, 'barrier runs=' + data.gen.length, 'mapped=' + data.mapped.length, 'posts=' + data.posts.length);
  }
  await b.close();
})();
