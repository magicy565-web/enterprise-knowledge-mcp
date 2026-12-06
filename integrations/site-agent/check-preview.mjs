// Run against the local SIM-77 pilot using the browser harness shipped with site-agent.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [siteAgent, runDirectory] = process.argv.slice(2);
const { launchStorefrontBrowser } = await import(pathToFileURL(resolve(
  siteAgent, 'commerce/testing/chromium.mjs')));
const result = JSON.parse(await readFile(join(runDirectory, 'result.json'), 'utf8'));
const receipt = JSON.parse(await readFile(result.private_evidence, 'utf8'));
const url = new URL(result.preview_url);
assert.equal(url.hostname, '127.0.0.1');
assert.deepEqual(receipt.fact.scope, { product: 'SIM-77', color: 'red' });
assert.equal(receipt.fact.amount, '120');
assert.equal(receipt.fact.unit, 'pairs');
const folder = join(runDirectory, 'review');
await mkdir(folder, { recursive: true });
const html = await (await fetch(url)).text();
await writeFile(join(folder, 'preview.html'), html);
const digest = createHash('sha256').update(html).digest('hex');
const observations = [];
const browser = await launchStorefrontBrowser();
try {
  for (const [width, height] of [[1366, 900], [390, 844]]) {
    const page = await browser.newPage({ viewport: { width, height }, locale: 'zh-CN' });
    const posts = [];
    page.on('request', request => { if (request.method() !== 'GET') posts.push(request.method()); });
    const response = await page.goto(url.href);
    assert.equal(response.status(), 200);
    assert.equal(await page.locator('h1').innerText(), 'SIM-77');
    assert.equal(await page.locator('.term p').innerText(), '红色款 120 双起订');
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    await page.screenshot({ path: join(folder, 'page-' + width + '.png'), fullPage: true });
    await page.getByText('起草询价', { exact: true }).click();
    const model = await page.getByLabel('型号').inputValue();
    const color = await page.getByLabel('颜色').inputValue();
    const initialDraft = await page.getByLabel('询价内容').inputValue();
    assert.deepEqual([model, color, initialDraft], ['SIM-77', '红色', '请提供 SIM-77 红色款的报价。']);
    assert.equal(await page.getByLabel('询价内容').isEditable(), true);
    await page.screenshot({ path: join(folder, 'inquiry-' + width + '.png'), fullPage: true });
    await page.getByLabel('询价内容').fill(initialDraft + ' 计划采购 240 双。');
    assert.match(await page.getByLabel('询价内容').inputValue(), /240 双/);
    assert.deepEqual(posts, []);
    observations.push({ width, height, model, color, initialDraft, posts });
    await page.close();
  }
} finally {
  await browser.close();
}
const report = { preview_revision: result.preview_revision, served_html_sha256: digest, observations };
await writeFile(join(folder, 'browser.json'), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));
