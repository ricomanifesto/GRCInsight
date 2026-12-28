const path = require('node:path');
const { devices, expect, test } = require('@playwright/test');

const screenshotDirectory = process.env.STATIC_ARTIFACT_SCREENSHOTS;
const expectedDigest = process.env.STATIC_ARTIFACT_DIGEST;
const viewports = {
  desktop: { viewport: { width: 1440, height: 900 } },
  phone: { ...devices['Pixel 7'] },
};

function collectPageFailures(page) {
  const failures = [];
  page.on('console', (message) => {
    if (message.type() === 'error') failures.push(`console: ${message.text()}`);
  });
  page.on('pageerror', (error) => failures.push(`page: ${error.message}`));
  page.on('requestfailed', (request) => failures.push(`request: ${request.url()}`));
  page.on('response', (response) => {
    if (response.status() >= 400) failures.push(`${response.status()} ${response.url()}`);
  });
  return failures;
}

async function capture(page, testInfo, name) {
  const target = screenshotDirectory
    ? path.join(screenshotDirectory, `grcinsight-${name}.png`)
    : testInfo.outputPath(`${name}.png`);
  await page.screenshot({ path: target, fullPage: true });
}

async function horizontalOverflow(page) {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

async function expectReadableFindingHeadings(page) {
  const headings = page.locator('.finding h3');
  await expect(headings.first()).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  const clipped = await headings.evaluateAll((items) => items
    .filter((item) => item.scrollHeight > item.clientHeight + 1 || item.scrollWidth > item.clientWidth + 1)
    .map((item) => item.textContent));
  expect(clipped, 'Finding headings should fit in full').toEqual([]);
}

async function newestArchive(page) {
  await page.goto('/archive/');
  const href = await page.locator('a[href$="Z/"]').first().getAttribute('href');
  expect(href).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z\/$/);
  return href;
}

test('the listener serves this GRCInsight artifact', async ({ request }) => {
  const response = await request.get('/');
  expect(response.ok()).toBeTruthy();
  const identity = response.headers()['x-static-artifact'] || '';
  expect(identity).toMatch(/^GRCInsight [0-9a-f]{64}$/);
  if (expectedDigest) expect(identity).toBe(`GRCInsight ${expectedDigest}`);
  expect(await response.text()).toContain('GRC Intelligence Report');
});

for (const [name, options] of Object.entries(viewports)) {
  test(`current and archived reports render from the artifact on ${name}`, async ({ browser }, testInfo) => {
    const context = await browser.newContext({ ...options, colorScheme: 'light', locale: 'en-US', timezoneId: 'UTC' });
    const page = await context.newPage();
    const failures = collectPageFailures(page);

    await page.goto('/');
    await expect(page.locator('.report-provenance')).toBeVisible();
    await expect(page.locator('nav.review-map')).toBeVisible();
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);
    await expectReadableFindingHeadings(page);
    await capture(page, testInfo, `current-${name}`);

    const archive = await newestArchive(page);
    await expect(page.locator('#archive-search')).toBeVisible();
    await expect(page.locator('#archive-control')).toBeVisible();
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);
    await page.goto(`/archive/${archive}`);
    await expect(page.locator('h1')).toBeVisible();
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);
    await expectReadableFindingHeadings(page);
    await capture(page, testInfo, `archive-${archive.replace('/', '')}-${name}`);

    await page.goto('/publication-history/');
    await expect(page.locator('h1')).toBeVisible();
    expect(failures).toEqual([]);
    await context.close();
  });
}

test('archive index filters reports locally and supports dark theme toggle', async ({ page }) => {
  const failures = collectPageFailures(page);
  await page.goto('/archive/#sources-by-control');
  const items = page.locator('.archive-list > li[data-report-key]');
  const total = await items.count();
  expect(total).toBeGreaterThan(0);
  await expect(page.locator('#archive-filter-status')).toHaveText(`Showing ${total} of ${total} archived reports.`);
  await expect(page.locator('#archive-filter-empty')).toBeHidden();

  await page.locator('#archive-control').selectOption({ index: 1 });
  const filtered = await page.locator('.archive-list > li[data-report-key]:not([hidden])').count();
  expect(filtered).toBeGreaterThan(0);
  expect(filtered).toBeLessThanOrEqual(total);
  await expect.poll(() => new URL(page.url()).hash).toBe('#sources-by-control');

  await page.locator('#archive-search').fill('no-report-should-match-this-token-99999');
  await expect(page.locator('#archive-filter-status')).toHaveText(`Showing 0 of ${total} archived reports.`);
  await expect(page.locator('#archive-filter-empty')).toBeVisible();

  await page.locator('#archive-filter-reset').click();
  await expect(page.locator('#archive-filter-status')).toHaveText(`Showing ${total} of ${total} archived reports.`);
  await expect(page.locator('#archive-filter-empty')).toBeHidden();
  await expect(page.locator('#archive-search')).toBeFocused();
  await expect.poll(() => new URL(page.url()).hash).toBe('#sources-by-control');

  const toggle = page.locator('#themeToggle');
  await toggle.click();
  await expect(page.locator('body')).toHaveClass(/\bdark\b/);
  await toggle.click();
  await expect(page.locator('body')).not.toHaveClass(/\bdark\b/);
  expect(failures).toEqual([]);
});

test('the current report and retained notice are readable without JavaScript', async ({ browser, request }, testInfo) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  const response = await page.goto('/');
  expect(response?.ok()).toBeTruthy();

  await expect(page.locator('h1')).toContainText('GRC Intelligence Report');
  await expect(page.locator('.report-provenance')).toBeVisible();
  await expect(page.locator('h3[id^="finding-"]').first()).toBeVisible();
  const state = await (await request.get('/publication-state.json')).json();
  if (state.outcome === 'retained') await expect(page.locator('.publication-notice')).toBeVisible();
  await capture(page, testInfo, 'current-no-js');
  await context.close();
});

test('review map links land on their evidence headings and the theme toggles', async ({ page }) => {
  const failures = collectPageFailures(page);
  await page.goto('/');
  const link = page.locator('nav.review-map a[href^="#finding-"]').first();
  const target = (await link.getAttribute('href')).slice(1);
  await link.click();
  await expect.poll(() => new URL(page.url()).hash).toBe(`#${target}`);
  await expect(page.locator(`h3#${target}`)).toBeInViewport();

  const toggle = page.locator('#themeToggle');
  await expect(page.locator('body')).not.toHaveClass(/\bdark\b/);
  await toggle.click();
  await expect(page.locator('body')).toHaveClass(/\bdark\b/);
  await expect(toggle).toHaveAttribute('aria-label', 'Switch to light theme');
  await toggle.click();
  await expect(page.locator('body')).not.toHaveClass(/\bdark\b/);
  expect(failures).toEqual([]);
});

test('pre-rendered review-map filter avoids post-load CLS and uses tabular numerals', async ({ page, request }) => {
  const failures = collectPageFailures(page);
  const rawResponse = await request.get('/');
  expect(rawResponse.ok()).toBeTruthy();
  const rawHtml = await rawResponse.text();
  expect(rawHtml).toContain('data-review-map-filter="true"');
  expect(rawHtml).not.toContain('<script src="static/renderer.js">');

  await page.addInitScript(() => {
    window.__clsTotal = 0;
    try {
      new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          if (!entry.hadRecentInput) window.__clsTotal += entry.value;
        }
      }).observe({ type: 'layout-shift', buffered: true });
    } catch {
      // Older engines without layout-shift observer keep default 0.
    }
  });

  await page.goto('/', { waitUntil: 'load' });
  await page.evaluate(
    () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
  );

  const metrics = await page.evaluate(() => {
    const status = document.querySelector('#review-map-status');
    return {
      cls: window.__clsTotal,
      statusFontVariantNumeric: status ? getComputedStyle(status).fontVariantNumeric : '',
    };
  });
  expect(metrics.cls).toBeLessThan(0.005);
  expect(metrics.statusFontVariantNumeric).toContain('tabular-nums');
  expect(failures).toEqual([]);
});
