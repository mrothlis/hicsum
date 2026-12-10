// Opens every main page in a real browser (Chromium) and checks:
//   1. Accessibility: axe-core's automated WCAG 2.0/2.1 A and AA rules.
//   2. Security policy: the browser blocked nothing (no Content Security
//      Policy violations), so the policy and the pages agree.
//   3. The scripted controls work under that policy: one-tap marks save,
//      "Mark everyone present" works, and the projector shows a code.
// Usage (CI does this): HICSUM_URL=http://127.0.0.1:8000 PASSWORD=... node check_pages.js
// Needs the demo data (manage.py load_demo). Exits 1 on any problem.
// Django's own admin pages are reported but don't fail the run.
const fs = require("fs");
const { chromium } = require("playwright");

const BASE = process.env.HICSUM_URL || "http://127.0.0.1:8000";
const PASSWORD = process.env.PASSWORD || "demo-pass-123";
const AXE = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
const SHOTS = process.env.SCREENSHOT_DIR || "";
const results = [];

async function signIn(context, user) {
  const page = await context.newPage();
  await page.goto(BASE + "/accounts/login/");
  await page.fill("input[name=username]", user);
  await page.fill("input[name=password]", PASSWORD);
  await Promise.all([page.waitForNavigation(), page.click("form.stack [type=submit]")]);
  return page;
}

async function check(page, path, { advisory = false, shot = "" } = {}) {
  const blocked = [];
  const listener = (m) => { if (/Content Security Policy|Refused to/.test(m.text())) blocked.push(m.text()); };
  page.on("console", listener);
  const resp = await page.goto(BASE + path);
  await page.waitForLoadState("networkidle");
  await page.evaluate(AXE + "\n;window.axe = axe; 0");
  const violations = await page.evaluate(async (tags) => {
    const r = await window.axe.run(document, { runOnly: { type: "tag", values: tags } });
    return r.violations.map((v) => `${v.id} (${v.impact}, ${v.nodes.length}x): ${v.help} [${v.nodes[0].target.join(" ")}]`);
  }, TAGS);
  page.off("console", listener);
  if (SHOTS && shot) await page.screenshot({ path: `${SHOTS}/${shot}.png`, fullPage: true });
  results.push({ path, status: resp.status(), violations, blocked, advisory });
}

function fail(path, message) { results.push({ path, status: 0, violations: [message], blocked: [] }); }

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const anon = await (await browser.newContext()).newPage();
  await check(anon, "/accounts/login/", { shot: "sign-in" });

  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const inst = await signIn(ctx, "demo.instructor");
  await check(inst, "/", { shot: "instructor-home" });
  const sectionHref = await inst.locator('a[href^="/sections/"]').first().getAttribute("href");
  for (const [p, shot] of [["", "section"], ["roster/", "roster"], ["report/", "report"], ["settings/", "settings"]]) {
    await check(inst, sectionHref + p, { shot });
  }
  // Take today's attendance, then use the one-tap grid.
  await inst.goto(BASE + sectionHref);
  await Promise.all([inst.waitForNavigation(), inst.click("text=Take")]);
  const meetingPath = new URL(inst.url()).pathname;
  await check(inst, meetingPath, { shot: "attendance-grid" });
  await inst.click("#all-present");
  await Promise.all([inst.waitForNavigation(), inst.click("button[value=save]")]);
  const firstRow = inst.locator("tr[data-enrollment]").first();
  await firstRow.locator("label.mark-A").click();
  await inst.waitForFunction(() => /Saved:/.test(document.getElementById("save-status").textContent), null, { timeout: 5000 })
    .catch(() => fail(meetingPath, "A one-tap change did not save"));
  await inst.reload();
  if (!(await inst.locator("tr[data-enrollment] input[value=A]").first().isChecked())) fail(meetingPath, "Saved mark did not stick");

  // The same grid on a phone: one card per student.
  const pctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true });
  const phone = await signIn(pctx, "demo.instructor");
  await check(phone, meetingPath, { shot: "attendance-grid-phone" });

  // Turn on "confirm each check-in" for this section (an optional safeguard).
  await inst.goto(BASE + sectionHref + "settings/");
  await inst.check("#id_confirm_checkins");
  await Promise.all([inst.waitForNavigation(), inst.click(".settings-form [type=submit]")]);
  await inst.goto(BASE + meetingPath);

  // Student check-in on the projector.
  await Promise.all([inst.waitForNavigation(), inst.click("text=Start student check-in")]);
  const projectorPath = new URL(inst.url()).pathname;
  await check(inst, projectorPath, { shot: "projector" });
  const code = (await inst.locator("#code").textContent()).trim();
  if (!/^[A-Z0-9]{6}$/.test(code)) fail(projectorPath, "No check-in code shown");
  const qrOk = await inst.evaluate(() => { const i = document.getElementById("qr"); return i && i.complete && i.naturalWidth > 0; });
  if (!qrOk) fail(projectorPath, "QR code did not load");

  const sctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true });
  const student = await signIn(sctx, "demo.student");
  await check(student, "/c/", { shot: "student-checkin" });
  await student.goto(BASE + "/c/");
  await student.fill("input[name=code]", code.toLowerCase());
  await Promise.all([student.waitForNavigation(), student.click("form.stack [type=submit]")]);
  if (!(await student.locator("h1").textContent()).includes("Check-in received")) fail("/c/", "Student check-in failed");
  else results.push({ path: "/c/ (done)", status: 200, violations: [], blocked: [] });
  if (SHOTS) await student.screenshot({ path: `${SHOTS}/student-checked-in.png`, fullPage: true });
  await check(student, "/me/", { shot: "student-record" });

  // The instructor sees the check-in waiting, and confirms it.
  await check(inst, meetingPath, { shot: "confirm-checkins" });
  if (await inst.locator("#pending-notice").isHidden()) fail(meetingPath, "Waiting check-in not shown");
  await Promise.all([inst.waitForNavigation(), inst.click("#pending-notice button")]);
  if (!(await inst.locator("#pending-notice").isHidden())) fail(meetingPath, "Confirm all did not clear the notice");

  const actx = await browser.newContext();
  const admin = await signIn(actx, "demo.admin");
  await check(admin, "/?term=DEMO");
  await check(admin, "/manage/last-attended/?term=DEMO", { shot: "admin-last-attended" });
  await check(admin, "/admin/", { advisory: true });

  await browser.close();
  let failed = false;
  for (const r of results) {
    const problems = [...r.violations, ...r.blocked];
    const bad = problems.length > 0 || r.status >= 400;
    console.log(`${bad ? (r.advisory ? "NOTE" : "FAIL") : "ok  "} ${r.status} ${r.path}`);
    for (const p of problems) console.log("     " + p);
    if (bad && !r.advisory) failed = true;
  }
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
