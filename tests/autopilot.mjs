// Flies each mission with a simple autopilot and checks the hook picks up and delivers every item.
// Usage: npm i three@0.170.0 playwright && node tests/autopilot.mjs [mission 0-3]
import { chromium } from 'playwright';
import path from 'path';
import { fileURLToPath } from 'url';
const VB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const NM = process.env.THREE_DIR || path.join(VB, 'node_modules/three');
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 760 } });
page.on('pageerror', e => console.log('PAGEERROR ' + e.message));
await page.routeWebSocket(/.*/, ws => {});
await page.route('**/*', r => { const u = new URL(r.request().url());
  if (u.hostname === 'cdn.jsdelivr.net') return r.fulfill({ path: path.join(NM, u.pathname.replace('/npm/three@0.170.0/', '')), contentType: 'text/javascript' });
  if (u.hostname === 'local.test') { const f = path.join(VB, u.pathname); return r.fulfill({ path: f, contentType: f.endsWith('.html') ? 'text/html' : f.endsWith('.js') ? 'text/javascript' : (f.endsWith('.json') ? 'application/json' : 'model/gltf-binary') }); }
  if (/fonts\.(googleapis|gstatic)/.test(u.hostname)) return r.continue(); return r.abort(); });
await page.goto('http://local.test/index.html' + (process.argv[2] ? '' : ''));
await page.waitForFunction(() => window.__oc, null, { timeout: 30000 });
const mission = +(process.argv[2] || 0);
const res = await page.evaluate(async (mission) => {
  const oc = window.__oc; const log = [];
  document.querySelector(`#missions button[data-m="${mission}"]`).click();
  const PAD = -Math.PI / 2 + 0.62;
  // simple autopilot: a PD on tip height and on yaw angle
  let thr = 0.58;
  const fly = (targetPsi, targetY, secs, stopWhen) => {
    for (let t = 0; t < secs; t += 0.02) {
      const tip = oc.hookTip(); const e = targetY - tip[1];
      const r = oc.sim(0, thr, 0); // read
      const dpsi = targetPsi - oc.st.psi;
      const pit = Math.max(-1, Math.min(1, dpsi * 2.2 - oc.st.psid * 1.4));
      thr = Math.max(0, Math.min(1, 0.585 + e * 2.2 - oc.st.thd * 0.25 + Math.abs(pit) * 0.03));
      oc.sim(0.02, thr, pit);
      if (stopWhen && stopWhen()) return true;
    }
    return false;
  };
  const its = oc.items();
  const m0 = oc.st.psi;
  for (const it of its) {
    const lp = oc.loop(it.n);
    const a = Math.atan2(-lp[2], lp[0]);
    let target = a; while (target < oc.st.psi) target += Math.PI * 2;
    fly(target - 0.25, lp[1] + 0.06, 12);                  // arrive above and before it
    fly(target - 0.15, lp[1] - 0.002, 4);                  // drop to loop height
    const got = fly(target + 0.1, lp[1] - 0.002, 4, () => oc.items().find(x => x.n === it.n).state === 'carried');
    log.push(it.n + ' hooked=' + got + ' tip=' + oc.hookTip().map(v => v.toFixed(3)) + ' loop=' + lp.map(v => v.toFixed(3)));
    if (!got) continue;
    let tp = PAD; while (tp < oc.st.psi) tp += Math.PI * 2;
    fly(tp, 0.22, 10);
    fly(tp, 0.055 + 0.07, 4);
    fly(tp, 0.03, 3, () => oc.items().find(x => x.n === it.n).state === 'rest');
    fly(tp, 0.2, 2);
    log.push(' -> ' + JSON.stringify(oc.items().find(x => x.n === it.n)));
  }
  return log;
}, mission);
console.log(res.join('\n'));
console.log(await page.evaluate(() => [document.getElementById('clock').textContent, document.getElementById('toast').textContent, document.getElementById('items').textContent]));
await page.waitForTimeout(2500);
await page.screenshot({ path: path.join(VB, 'tests', 'autopilot-' + mission + '.png') });
await browser.close();
