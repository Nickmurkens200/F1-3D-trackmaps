// Loads circuits in the web app (headless Chromium) and saves what the app actually built
// to review/<slug>/world.json.   usage: node tools/review/dump.js [slug ...]   (no slug = all)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '../..'), WEB = path.join(ROOT, 'web');
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json' };
(async () => {
  const html = fs.readFileSync(path.join(WEB, 'index.html'), 'utf8');
  const all = [...html.matchAll(/slug:'([a-z-]+)'/g)].map(m => m[1]);
  const slugs = process.argv.slice(2).length ? process.argv.slice(2) : all;
  const b = await chromium.launch({ args: ['--use-gl=angle'] });
  const p = await b.newPage({ viewport: { width: 800, height: 500 } });
  await p.route('**/*', (r) => {
    const u = new URL(r.request().url()); if (u.hostname !== 'web.local') return r.fulfill({ status: 404, body: '' });
    const f = path.join(WEB, decodeURIComponent(u.pathname));
    if (!f.startsWith(WEB) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) return r.fulfill({ status: 404, body: '' });
    r.fulfill({ status: 200, body: fs.readFileSync(f), contentType: types[path.extname(f)] || 'application/octet-stream' });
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
