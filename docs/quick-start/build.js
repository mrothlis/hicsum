// Rebuilds docs/faculty-quick-start.pdf from faculty-quick-start.html.
//   cd tests/browser && npm install && node ../../docs/quick-start/build.js
// (Run from tests/browser so it finds Playwright.) The PDF is tagged, so
// screen readers can follow its headings, lists and image descriptions.
const path = require("path");
const { chromium } = require(require.resolve("playwright", { paths: [process.cwd()] }));

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const page = await browser.newPage();
  await page.goto("file://" + path.join(__dirname, "faculty-quick-start.html"));
  await page.pdf({ path: path.join(__dirname, "..", "faculty-quick-start.pdf"), format: "Letter", tagged: true, outline: true, printBackground: true });
  await browser.close();
})();
