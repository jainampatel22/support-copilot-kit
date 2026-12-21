// Headless check of a deployed (or local) web app, through the same-origin /api rewrite:
// landing -> Open dashboard -> ask -> click a citation -> an unanswerable question escalates ->
// draft a reply -> approve -> the Drafts queue and the audit log show the approval.
//   WEB_URL=https://<web-app>.vercel.app node scripts/verify-live.mjs
// CHROMIUM_PATH points Playwright at an existing Chromium if its own download is missing.
// SHOT=path.png saves a screenshot of the approved draft at the end.
import { chromium } from "playwright";

const WEB = (process.env.WEB_URL ?? `http://localhost:${process.env.WEB_PORT ?? 3301}`).replace(/\/$/, "");
const AGENT = `Live check ${new Date().toISOString().slice(11, 19)}`;
const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH || undefined });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: "reduce" });
page.setDefaultTimeout(45000);
const step = (s) => console.log(`ok  ${s}`);
const flat = (s) => s.replace(/\s+/g, " ").trim();

async function ask(question, mode = "answer") {
  await page.getByRole("button", { name: mode === "draft" ? "Draft a reply" : "Ask a question", exact: true }).click();
  await page.getByLabel(mode === "draft" ? "Customer message" : "Question").fill(question);
  await page.getByRole("button", { name: mode === "draft" ? "Draft reply" : "Ask", exact: true }).click();
}

try {
  await page.goto(`${WEB}/`);
  await page.getByRole("heading", { level: 1 }).waitFor();
  step(`landing ${WEB}/ (${await page.title()})`);

  await page.getByRole("link", { name: "Open dashboard" }).first().click();
  await page.waitForURL(`${WEB}/app`);
  await page.getByRole("heading", { name: "Overview", level: 1 }).waitFor();
  await page.getByText(/Public demo: data resets/).waitFor({ timeout: 10000 }).catch(() => {}); // public demo only
  const note = (await page.locator("main").innerText()).includes("Public demo: data resets when the server restarts");
  const mode = flat(await page.locator("aside").first().innerText()).match(/Demo mode · offline|live: \S+/)?.[0] ?? "?";
  step(`dashboard: mode badge "${mode}", public demo note ${note ? "shown" : "absent"}`);

  await page.getByLabel("Signed in as").fill(AGENT).catch(() => {});
  await page.getByRole("navigation", { name: "Dashboard" }).getByRole("link", { name: "Ask" }).click();
  await page.waitForURL(`${WEB}/app/ask`);
  await page.getByLabel("Signed in as").fill(AGENT);
  await ask("How long do ACH payments take to clear?");
  const answer = page.locator('[data-testid="answer"]');
  await answer.waitFor();
  const writer = flat(await page.getByTestId("writer-badge").innerText());
  step(`answer: "${flat(await answer.innerText()).slice(0, 110)}" (${writer})`);

  await answer.locator("button").first().click();
  const passage = page.locator("aside mark").first();
  await passage.waitFor();
  const title = await page.locator("aside h3").first().innerText();
  step(`citation [1] opens "${title}", highlighted: "${flat(await passage.innerText()).slice(0, 80)}"`);

  await ask("Can my clients pay invoices with PayPal?");
  await page.getByText("I don't know. Escalate.").waitFor();
  await page.getByRole("button", { name: /^Escalate to / }).click();
  const queued = page.getByText(/Queued for /).first();
  await queued.waitFor();
  step(`unanswerable question escalated: "${flat(await queued.innerText())}"`);

  await ask(
    "Hi, this is Sam (sam.okafor@brightlane.example). We are on the annual plan for workspace LDG-204117 and paid 6 weeks ago. Can we still get a refund on our annual plan?",
    "draft",
  );
  await page.getByText("Draft reply for review").waitFor();
  const draftId = (await page.locator("aside").getByText(/^tr_/).first().innerText().catch(() => "")) || "?";
  const draftText = await page.getByLabel("Draft reply").inputValue();
  if (/sam\.okafor|LDG-204117/.test(draftText)) throw new Error("draft contains customer personal data");
  step(`draft written (trace ${draftId}), no customer email or workspace id in it`);
  await page.getByRole("button", { name: "Approve and copy" }).click();
  await page.getByText(/Approved by .* and copied/).first().waitFor();
  step("draft approved");

  await page.getByRole("navigation", { name: "Dashboard" }).getByRole("link", { name: "Drafts" }).click();
  await page.waitForURL(`${WEB}/app/drafts`);
  await page.getByRole("button", { name: /^Approved/ }).click();
  await page.locator("li", { hasText: AGENT }).first().waitFor();
  step(`Drafts queue shows the draft approved by "${AGENT}"`);

  await page.getByRole("navigation", { name: "Dashboard" }).getByRole("link", { name: "Audit log" }).click();
  await page.waitForURL(`${WEB}/app/audit`);
  const row = page.locator("tbody tr", { hasText: "draft approved" }).filter({ hasText: AGENT }).first();
  await row.waitFor();
  const replays = await page.locator("tbody tr", { hasText: "demo replay" }).count();
  step(`audit log has the approval by "${AGENT}" (demo replay rows on this instance: ${replays})`);
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });
  console.log("live check passed");
} catch (err) {
  console.error(`FAILED at ${page.url()}: ${err.message.split("\n")[0]}`);
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT.replace(/\.png$/, "-fail.png") });
  process.exitCode = 1;
} finally {
  await browser.close();
}
