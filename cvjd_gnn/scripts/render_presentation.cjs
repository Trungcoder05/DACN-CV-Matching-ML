// Render the self-contained report and verify that each slide fits on its page.
const { chromium } = require('../.cache/browser-qa/node_modules/playwright');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

(async () => {
  const out = path.resolve(__dirname, '../reports/presentation_2026-11-28');
  const browser = await chromium.launch({channel:'chrome', headless:true, timeout:20000});
  try {
    const page = await browser.newPage({viewport:{width:1200,height:850}, deviceScaleFactor:1});
    const errors=[];
    page.on('pageerror', e => errors.push(e.message));
    await page.emulateMedia({media:'print'});
    await page.goto(pathToFileURL(path.join(out,'presentation.html')).href, {waitUntil:'load'});
    await page.evaluate(() => document.fonts.ready);
    const checks = await page.evaluate(() => [...document.querySelectorAll('.page')].map((p,i) => {
      const content=p.querySelector('.content'), footer=p.querySelector('footer');
      const bounds=content.getBoundingClientRect(), bottom=footer.getBoundingClientRect().top;
      const children=[...content.children].map(e=>e.getBoundingClientRect());
      const maxBottom=Math.max(...children.map(r=>r.bottom));
      return {page:i+1, title:p.querySelector('h1').textContent, overflow:content.scrollWidth>content.clientWidth+1 || maxBottom>bottom-5,
        bottomSpace:Math.round(bottom-maxBottom), widthOverflow:content.scrollWidth-content.clientWidth,
        images:[...p.querySelectorAll('img')].every(img=>img.complete&&img.naturalWidth>0)};
    }));
    fs.writeFileSync(path.join(out,'layout_validation.json'),JSON.stringify({errors,pages:checks},null,2));
    if(errors.length || checks.some(p=>p.overflow || !p.images)) throw Error(JSON.stringify({errors,problems:checks.filter(p=>p.overflow||!p.images)}));
    await page.pdf({path:path.join(out,'presentation_base.pdf'),printBackground:true,preferCSSPageSize:true,tagged:true});
    for(const index of [0,4,7,9,10,14]) {
      await page.locator('.page').nth(index).screenshot({path:path.join(out,`preview_${String(index+1).padStart(2,'0')}.png`)});
    }
    console.log(JSON.stringify({pages:checks.length,layout:'all slides fit',screenshots:[1,5,8,10,11,15],pdf:path.join(out,'presentation_base.pdf')}));
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
