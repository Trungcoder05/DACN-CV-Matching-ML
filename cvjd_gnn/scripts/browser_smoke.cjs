// Manual browser integration check; no personal CV data or external submission.
const { chromium } = require('../.cache/browser-qa/node_modules/playwright');
const fs = require('node:fs');
(async () => {
  const browser = await chromium.launch({channel: 'chrome', headless: true});
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 1000}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('http://127.0.0.1:8000', {waitUntil: 'networkidle'});
    await page.selectOption('#run-select', 'team_weak_v1');
    await page.click('#file-tab');
    await page.setInputFiles('#cv-file', '.cache/ocr_test.png');
    await page.waitForFunction(() => document.querySelector('#cv-text').value.includes('Python'), {timeout: 45000});
    await page.waitForFunction(() => !document.querySelector('#analyze-button').disabled);
    const extracted = await page.locator('#cv-text').inputValue();
    if (!extracted.includes('SQL')) throw new Error('OCR did not populate text');
    await page.click('#analyze-button');
    await page.locator('.job-card').first().waitFor({timeout: 90000});
    const href = await page.locator('.apply-link').first().getAttribute('href');
    if (!href.startsWith('https://jobs.smartrecruiters.com/')) throw new Error('Missing employer apply link');
    await page.screenshot({path: 'reports/web_desktop.png', fullPage: true});
    const downloadEvent = page.waitForEvent('download');
    await page.click('#export-button');
    const download = await downloadEvent;
    await download.saveAs('.cache/browser_results.csv');
    await page.selectOption('#market', 'international');
    await page.uncheck('#entry-only');
    await page.click('#analyze-button');
    await page.locator('.job-card').first().waitFor({timeout: 90000});
    if (!(await page.locator('#result-summary').textContent()).includes('tin sau lọc')) throw new Error('Missing feed metadata');
    await page.setViewportSize({width: 390, height: 844});
    await page.screenshot({path: 'reports/web_mobile.png', fullPage: true});
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    if (overflow) throw new Error('Mobile horizontal overflow');
    await page.selectOption('#search-mode', 'catalog');
    await page.selectOption('#run-select', 'demo_try_01');
    await page.click('#sample-button');
    await page.click('#analyze-button');
    await page.locator('.job-card').first().waitFor({timeout: 30000});
    if (errors.length) throw new Error(errors.join('\n'));
    const report = {passed: true, checks: ['Chrome desktop + mobile', 'image OCR upload', 'live VN + international feed', 'employer link', 'CSV download', 'legacy demo', 'no JS exceptions', 'no mobile overflow']};
    fs.writeFileSync('reports/browser_smoke.json', JSON.stringify(report,null,2));
    console.log(JSON.stringify(report));
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
