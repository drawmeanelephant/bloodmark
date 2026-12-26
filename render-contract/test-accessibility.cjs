const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const root = path.join(__dirname, '..');
const script = fs.readFileSync(path.join(__dirname, 'islands-v1.js'), 'utf8');
const css = fs.readFileSync(path.join(__dirname, 'site-v1.css'), 'utf8');
const html = fs.readFileSync(path.join(__dirname, 'goldens/components.html'), 'utf8');
const contract = fs.readFileSync(path.join(root, 'RENDER-CONTRACT.md'), 'utf8');
assert.equal(contract.split('```javascript\n')[1].split('```')[0], script, 'documented script must match asset');
assert.equal((html.match(/<script\b/g) || []).length, 1, 'fixture includes the island once');
const csp = "default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; form-action 'none'; frame-ancestors 'none'";

(async () => {
  const browser = await chromium.launch({headless: true, executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
  try {
    async function open(javaScriptEnabled) {
      const context = await browser.newContext({javaScriptEnabled});
      await context.route('http://bloodmark.test/**', async route => {
        const url = new URL(route.request().url());
        if (url.pathname === '/') return route.fulfill({status: 200, contentType: 'text/html', headers: {'Content-Security-Policy': csp}, body: html});
        if (url.pathname === '/_bloodmark/islands-v1.js') return route.fulfill({status: 200, contentType: 'application/javascript', body: script});
        if (url.pathname === '/_bloodmark/site-v1.css') return route.fulfill({status: 200, contentType: 'text/css', body: css});
        return route.fulfill({status: 404});
      });
      const page = await context.newPage();
      await page.goto('http://bloodmark.test/');
      return {context, page};
    }
    const plain = await open(false);
    assert.equal(await plain.page.locator('.bloodmark-slider li:visible').count(), 4);
    assert.equal(await plain.page.locator('button').count(), 0);
    await plain.page.keyboard.press('Tab');
    assert.equal(await plain.page.evaluate(() => document.activeElement.tagName), 'SUMMARY');
    await plain.page.keyboard.press('Enter');
    assert.equal(await plain.page.locator('details').evaluate(el => el.open), true);
    assert.equal(await plain.page.locator('details p').isVisible(), true);
    await plain.context.close();

    const enhanced = await open(true);
    const page = enhanced.page;
    assert.equal(await page.locator('.bloodmark-slider li:visible').count(), 4);
    assert.deepEqual(await page.locator('button').allTextContents(), ['Previous slide', 'Next slide', 'Previous slide', 'Next slide']);
    const first = page.locator('.bloodmark-slider').first();
    const buttons = first.locator('button');
    await buttons.nth(1).focus();
    await page.keyboard.press('Enter');
    const focused = first.locator('li').nth(1);
    assert.equal(await focused.evaluate(el => el === document.activeElement), true);
    const outline = await focused.evaluate(el => { const s = getComputedStyle(el); return {style: s.outlineStyle, width: s.outlineWidth}; });
    assert.notEqual(outline.style, 'none');
    assert.ok(parseFloat(outline.width) > 0);
    await buttons.nth(1).focus();
    await page.keyboard.press('Space');
    assert.equal(await first.locator('li').nth(0).evaluate(el => el === document.activeElement), true);
    await buttons.nth(0).focus();
    await page.keyboard.press('Enter');
    assert.equal(await first.locator('li').nth(1).evaluate(el => el === document.activeElement), true);
    const second = page.locator('.bloodmark-slider').nth(1);
    await second.locator('button').nth(1).focus();
    await page.keyboard.press('Enter');
    assert.equal(await second.locator('li').nth(1).evaluate(el => el === document.activeElement), true);
    assert.equal(await page.locator('.bloodmark-slider li:visible').count(), 4);
    await enhanced.context.close();
    console.log('Accessibility interaction checks passed');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
