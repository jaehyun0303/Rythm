// 사용법: node render.js <시작프레임> <끝프레임(미포함)> <출력폴더> [fps=30] [dsf=1.5]
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [s, e, dir, fps = 30, dsf = 1.5] = [Number(process.argv[2]), Number(process.argv[3]), process.argv[4], Number(process.argv[5] || 30), Number(process.argv[6] || 1.5)];
  fs.mkdirSync(dir, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: dsf });
  await p.goto('http://localhost:8766/promo/ad.html');
  await p.waitForFunction(() => window.__ready === true, null, { timeout: 60000 });
  const t0 = Date.now();
  for (let f = s; f < e; f++) {
    await p.evaluate((t) => window.__seek(t), f / fps);
    await p.screenshot({ path: `${dir}/${String(f).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 93 });
  }
  console.log(`frames ${s}-${e - 1} done in ${((Date.now() - t0) / 1000).toFixed(1)}s (${((Date.now() - t0) / (e - s)).toFixed(0)} ms/frame)`);
  await b.close();
})();
