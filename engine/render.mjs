// Render the built HTML pages to PDF and run the layout gate: no page may overflow its frame, no text may be cut.
// Usage: node engine/render.mjs <out dir> <name> [<name> ...]
// PDFs are written to a temporary name. They get their real name only when every page of every file passes.
// On a failure no PDF is left behind, so a broken pack can never be delivered. Exit code 2 = layout failure.
import { createRequire } from 'node:module';
import path from 'node:path';
import fs from 'node:fs';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const [outDir, ...names] = process.argv.slice(2);
const finalPdf = name => path.resolve(outDir, `${name}.pdf`);
const tempPdf = name => path.resolve(outDir, `${name}.pdf.tmp`);
const browser = await chromium.launch();
let failed = false;
const done = [];
try {
  for (const name of names) {
    fs.rmSync(finalPdf(name), { force: true }); // an old PDF must not survive a failed run
    let bad = false;
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    await page.goto('file://' + path.resolve(outDir, `${name}.html`));
    await page.evaluate(() => document.fonts.ready);
    // Layout gate: any element that spills out of its page, any box or part of a page too small for what it holds,
    // any clamped text that is cut.
    const problems = await page.evaluate(() => {
      const out = [];
      const short = el => (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 50);
      document.querySelectorAll('.page').forEach((pg, i) => {
        const where = `page ${i + 1} "${pg.dataset.title || ''}"`;
        const box = pg.getBoundingClientRect();
        const limit = box.bottom - 34; // keep clear of the footer
        let worst = 0, who = '';
        pg.querySelectorAll('.body *').forEach(el => {
          const r = el.getBoundingClientRect();
          if (r.height && r.bottom - limit > worst) { worst = r.bottom - limit; who = (el.className || el.tagName) + ': ' + short(el); }
          if (r.width && r.right > box.right - 20 && !el.closest('td')) out.push(`${where}: element runs off the right edge (${short(el)})`);
        });
        // A box whose own content spills out of it will overlap its neighbours.
        pg.querySelectorAll('.card, .opp, .msg, .person, .pin, .obs, .stage, .chip, .ccard, .aibox, .pstep, .dcard').forEach(el => {
          if (el.scrollHeight - el.clientHeight > 3) out.push(`${where}: a box is too small for its text (${short(el)})`);
        });
        // A part of the page that is squeezed (flex or grid with min-height 0) hides its overflow: what does not fit runs
        // under the part below it, and stays above the footer, so the check above cannot see it.
        // So: no flex or grid container may hold more than it has room for when another part of the page sits below it.
        const squeezed = [];
        pg.querySelectorAll('.body *').forEach(el => {
          if (!el.clientHeight || el.closest('svg, table')) return;
          if (!/flex|grid/.test(getComputedStyle(el).display)) return;
          const over = el.scrollHeight - el.clientHeight;
          if (over <= 3) return;
          const r = el.getBoundingClientRect();
          const inkBottom = r.bottom + over;
          for (let node = el; node && !node.classList.contains('body'); node = node.parentElement) {
            for (let below = node.nextElementSibling; below; below = below.nextElementSibling) {
              const b = below.getBoundingClientRect();
              if (b.height && b.top >= r.bottom - 1 && b.top < inkBottom - 3 && b.left < r.right && b.right > r.left) {
                squeezed.push({ el, over, below });
                return;
              }
            }
          }
        });
        // Name the innermost part only: its parents overflow by the same content.
        squeezed.filter(a => !squeezed.some(b => b !== a && a.el.contains(b.el))).forEach(({ el, over, below }) =>
          out.push(`${where}: this part holds ${Math.round(over)}px more than fits and runs under "${short(below).slice(0, 30)}". Shorten it or give it fewer rows (${short(el)})`));
        // Clamped text hides its overflow. A reader of the PDF cannot see what was cut, so a cut is a failure.
        pg.querySelectorAll('.clamp2, .clamp3, .nocut').forEach(el => {
          if (el.scrollHeight - el.clientHeight > 2 || el.scrollWidth - el.clientWidth > 2) out.push(`${where}: text is cut off, shorten it (${short(el)})`);
        });
        if (worst > 1) out.push(`${where}: content overflows by ${Math.round(worst)}px (${who})`);
      });
      return out;
    });
    if (problems.length) { failed = true; bad = true; console.log(`LAYOUT FAIL ${name}\n  ` + [...new Set(problems)].slice(0, 14).join('\n  ')); }
    await page.emulateMedia({ media: 'print' });
    await page.pdf({ path: tempPdf(name), width: '1280px', height: '720px', printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
    const pages = await page.locator('.page').count();
    done.push({ name, pages, bad });
    if (process.env.SHOTS) {
      const dir = path.resolve(outDir, 'shots'); fs.mkdirSync(dir, { recursive: true });
      const els = await page.locator('.page').all();
      for (let i = 0; i < els.length; i++) await els[i].screenshot({ path: path.join(dir, `${name}-${String(i + 1).padStart(2, '0')}.png`) });
    }
    await page.close();
  }
} catch (err) {
  for (const name of names) fs.rmSync(tempPdf(name), { force: true });
  await browser.close();
  console.error(`Render failed: ${err.message}`);
  process.exit(1);
}
await browser.close();
// All or nothing: the pack is delivered as a set, so one failing file holds back every PDF.
for (const { name, pages, bad } of done) {
  if (failed) {
    fs.rmSync(tempPdf(name), { force: true });
    console.log(`${bad ? 'layout failed' : 'held back  '}  ${name}  ${pages} pages  (no PDF written)`);
  } else {
    fs.renameSync(tempPdf(name), finalPdf(name));
    console.log(`ok  ${name}.pdf  ${pages} pages`);
  }
}
process.exit(failed ? 2 : 0);
