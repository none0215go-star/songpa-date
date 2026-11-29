const { chromium } = require('playwright');
(async () => {
  const [out, n] = process.argv.slice(2);
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
  for (let i = 1; i <= +n; i++) {
    const f = `${out}/slide${String(i).padStart(2, '0')}`;
    await pg.goto(`file://${f}.html`);
    await pg.evaluate(() => document.fonts.ready);
    await pg.waitForTimeout(300);
    await pg.screenshot({ path: `${f}.png` });
    console.log('rendered', i);
  }
  await b.close();
})();
