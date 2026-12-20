const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');
(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  page.on('pageerror', error => console.error('Browser script error:', error.message));
  page.on('console', msg => { if (msg.type() === 'error') console.error('Browser console:', msg.text()); });
  try {
  const prefix = `/projects/${process.env.GPTCLAW_PROJECT_ID}`;
  const origin = process.env.GPTCLAW_BROWSER_URL || 'http://web:3000';
  if (!process.env.GPTCLAW_BROWSER_URL) {
    // Exercise the real separate API while preserving the UI's same-origin URL.
    await page.route('**' + prefix + '/api/**', async route => {
      const url = new URL(route.request().url());
      const response = await route.fetch({ url: 'http://api:8000' + url.pathname + url.search });
      await route.fulfill({ response });
    });
  }
  const target = origin + prefix + '/';
  for (let attempt = 0; attempt < 60; attempt++) {
    try { const response = await page.request.get(target); if (response.ok()) break; } catch {}
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  await page.goto(target);
  await page.addScriptTag({ path: "/checks/axe.min.js" });
  const accessibility = await page.evaluate(async () => axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
  assert.deepEqual(accessibility.violations.map(v => ({ id: v.id, nodes: v.nodes.length })), [], "Accessibility violations");
  await page.emulateMedia({ reducedMotion: "reduce" });

  await require('./journey.cjs')(page, prefix);
  await page.setViewportSize({ width: 390, height: 844 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await page.screenshot({ path: '/checks/output/journey.png', fullPage: true });
  const startupMs = Date.now() - Number(process.env.GPTCLAW_SAMPLE_START_MS);
  const samples = [];
  await page.request.get(target);
  const warmup = process.env.QUALITY_BENCHMARK === '1' ? 30000 : 250;
  await new Promise(resolve => setTimeout(resolve, warmup));
  for (let run = 0; run < 3; run++) {
    const times = [];
    for (let request = 0; request < 200; request++) {
      const start = performance.now();
      const response = await page.request.get(target, { maxRedirects: 0 });
      assert.equal(response.status(), 200); await response.body(); times.push(performance.now() - start);
    }
    times.sort((a, b) => a - b); samples.push(times[Math.ceil(times.length * .95) - 1]);
  }
  samples.sort((a, b) => a - b);
  require('node:fs').writeFileSync('/checks/output/http-sample.json', JSON.stringify({ startup_ms: startupMs, latency_ms: samples[1], run_p95_ms: samples, warmup_ms: warmup, requests_per_run: 200, repetitions: 3, driver: 'Playwright group web route; preinitialized API/database' }));

  } catch (error) { await page.screenshot({ path: '/checks/output/failure.png', fullPage: true }); await page.unrouteAll({ behavior: 'wait' }); await browser.close(); throw error; }
  await page.unrouteAll({ behavior: 'wait' });
  await browser.close();
  console.log('Browser CRUD, refresh retention, plain text, failed draft, labels/keyboard and responsive checks passed.');
})().catch(error => { console.error(error.message); process.exit(1); });
