const assert = require('node:assert/strict');
const fs = require('node:fs');
const scenario = require('./scenario.cjs');
(async () => {
  let ready = false;
  for (let attempt = 0; attempt < 30; attempt++) {
    try { await scenario.read(); ready = true; break; } catch { await new Promise(resolve => setTimeout(resolve, 500)); }
  }
  assert(ready, 'Python API did not become ready');
  const file = '/output/native-v1.json';
  if (process.env.GPTCLAW_COMPAT_PHASE === 'before') {
    fs.writeFileSync(file, JSON.stringify(await scenario.before()));
  } else {
    assert.equal(process.env.GPTCLAW_COMPAT_PHASE, 'after');
    await scenario.after(JSON.parse(fs.readFileSync(file, 'utf8')));
  }
  console.log('PASS: retained native v1 client ' + process.env.GPTCLAW_COMPAT_PHASE + ' migration');
})().catch(() => { console.error('Retained native API contract check failed'); process.exitCode = 1; });
