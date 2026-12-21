// Clicks through the running demo (make demo) with headless Chromium and captures the README screenshots.
// It doubles as a smoke test: every step waits for the real UI state and fails loudly if it never shows.
import { chromium } from "playwright";
import { copyFile, mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const BASE = process.env.WEB_URL ?? "http://localhost:3301";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(HERE, "../../docs");
const PUBLIC = path.resolve(HERE, "../public");
const step = (s) => console.log(`ok  ${s}`);

// CHROMIUM_PATH lets you reuse an already installed Chromium instead of "npx playwright install".
const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH || undefined });
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, reducedMotion: "reduce" });
const page = await ctx.newPage();
await mkdir(OUT, { recursive: true });

async function ask(question, mode = "answer") {
  if (mode === "draft") await page.getByRole("button", { name: "Draft a reply", exact: true }).click();
  else await page.getByRole("button", { name: "Ask a question", exact: true }).click();
  await page.getByLabel(mode === "draft" ? "Customer message" : "Question").fill(question);
  await page.getByRole("button", { name: mode === "draft" ? "Draft reply" : "Ask", exact: true }).click();
}

// 1. Landing, then the "Open dashboard" CTA.
await page.goto(BASE, { waitUntil: "networkidle" });
await page.getByRole("heading", { level: 1 }).waitFor();
step("landing loaded");
await page.getByRole("link", { name: "Open dashboard" }).first().click();
await page.waitForURL(`${BASE}/app`);
await page.getByRole("heading", { name: "Overview", level: 1 }).waitFor();
step("Open dashboard -> /app overview");

// 2. Ask a question where an old ticket disagrees with a newer release note.
await page.getByRole("navigation", { name: "Dashboard" }).getByRole("link", { name: "Ask" }).click();
await page.waitForURL(`${BASE}/app/ask`);
await ask("A ticket from February says the Scale plan API limit is 300 requests per minute. Is that still right?");
const chips = page.locator('[data-testid="answer"] p button');
await chips.first().waitFor();
await chips.first().click();
await page.locator("mark").first().waitFor();
const note = await page.locator('[data-testid="freshness-notes"] p').first().textContent();
step(`freshness note shown: "${note?.trim().slice(0, 80)}..."`);
await page.getByText(/^Updated 2025-/).first().waitFor();
step("citation shows its source date");
await page.screenshot({ path: `${OUT}/4-ask-citations.png` });
await copyFile(`${OUT}/4-ask-citations.png`, `${PUBLIC}/product-ask.png`);
await page.getByRole("button", { name: "Trace", exact: true }).click();
await page.locator('[data-testid="trace-conflicts"]').waitFor();
step("trace shows which source was set aside and why");
await page.locator('[data-testid="feedback"]').getByRole("button", { name: "Helpful" }).click();
await page.locator('[data-testid="feedback-status"]').getByText("Marked helpful").waitFor();
step("marked the answer helpful");

// 3. An answer that is wrong: the agent marks it and names the right source.
await ask("What happens to our data after we cancel the subscription?");
await chips.first().waitFor();
await page.locator('[data-testid="feedback"]').getByRole("button", { name: "Wrong" }).click();
await page.locator("#fb-source").selectOption({ label: "Cancelling your subscription" });
await page.getByPlaceholder("What was wrong? (optional)").fill("Should say data is deleted after 90 days");
await page.getByRole("button", { name: "Save as wrong" }).click();
await page.locator('[data-testid="feedback-status"]').getByText("Saved as wrong").waitFor();
step("marked a wrong answer with the correct source; saved for the regression set");

// 4. Unanswerable question: the guard escalates.
await ask("Can my clients pay invoices with PayPal?");
await page.getByRole("heading", { name: "I don't know. Escalate." }).waitFor();
step("unanswerable question -> I don't know. Escalate.");
await page.getByPlaceholder(/^Note for tier 2/).fill("Customer asks about PayPal. Not in docs, product to confirm.");
await page.getByRole("button", { name: /^Escalate to tier 2/ }).click();
await page.getByText("Queued for tier 2").waitFor();
step("escalated to tier 2 with the trace attached");
await page.screenshot({ path: `${OUT}/5-escalate.png` });

// 5. Draft reply where an internal runbook is relevant: shown to the agent, kept out of the draft.
await ask(
  "Hi, this is Sam (sam.okafor@brightlane.example). We are on the annual plan for workspace LDG-204117 and paid 6 weeks ago. Can we still get a refund on our annual plan?",
  "draft",
);
await page.getByRole("heading", { name: "Draft reply for review" }).waitFor();
await page.locator('[data-testid="internal-evidence"]').getByText("Refund exceptions (internal)").waitFor();
const draftText = await page.getByLabel("Draft reply").inputValue();
if (/finance lead|prorated/i.test(draftText)) throw new Error("internal runbook text leaked into the draft");
step("draft quotes public policy only; internal runbook shown to the agent, not in the draft");
await page.screenshot({ path: `${OUT}/9-draft-internal.png`, fullPage: true });
await page.getByRole("navigation", { name: "Dashboard" }).getByRole("link", { name: /Drafts/ }).click();
await page.waitForURL(`${BASE}/app/drafts`);
const card = page.locator("li[data-draft]").first();
await card.getByText("[EMAIL]").first().waitFor();
await card.getByRole("button", { name: "Approve and copy" }).click();
await card.getByText("Nothing was sent automatically").waitFor();
step("draft approved from the queue (customer email shown as [EMAIL], account id as [ACCOUNT_ID])");
await page.screenshot({ path: `${OUT}/6-drafts-approved.png` });

// 5. Overview with the activity above, plus sources, audit and evals pages.
await page.goto(`${BASE}/app`, { waitUntil: "networkidle" });
await page.getByText("Recent questions").waitFor();
await page.locator("main ul li a").first().waitFor();
await page.locator('[data-testid="feedback-panel"]').getByText("should cite").waitFor();
await page.screenshot({ path: `${OUT}/3-dashboard-overview.png` });
step("overview KPIs, recent questions and agent feedback");
await page.goto(`${BASE}/app/audit`, { waitUntil: "networkidle" });
await page.getByText("draft approved").first().waitFor();
step("audit log shows the approval");
await page.goto(`${BASE}/app/sources`, { waitUntil: "networkidle" });
await page.getByRole("heading", { name: "Documents" }).waitFor();
await page.locator('[data-testid="source-status"]').getByText("internal-notes").waitFor();
await page.screenshot({ path: `${OUT}/10-sources.png` });
step("sources page shows per-source status and visibility");
await page.goto(`${BASE}/app/evals`, { waitUntil: "networkidle" });
await page.getByText("Blind, v3", { exact: true }).waitFor();
await page.locator('[data-testid="injection"]').waitFor();
await page.screenshot({ path: `${OUT}/7-evals.png`, fullPage: true });
step("evals page");

// 6. Landing hero (now showing the fresh product screenshot) and the evals section.
await page.goto(BASE, { waitUntil: "networkidle" });
await page.locator('img[src="/product-ask.png"]').evaluate((img) => img.complete || new Promise((r) => (img.onload = r)));
await page.screenshot({ path: `${OUT}/1-landing-hero.png` });
await page.locator("#evals").scrollIntoViewIfNeeded();
await page.locator("section#evals").screenshot({ path: `${OUT}/2-landing-evals.png` });
step("landing hero and evals section");
await page.locator("#operate").scrollIntoViewIfNeeded();
await page.locator("section#operate").screenshot({ path: `${OUT}/11-landing-operate.png` });
await page.locator("#run").scrollIntoViewIfNeeded();
await page.getByRole("tab", { name: "Deploy" }).click();
await page.getByText("smoke test passed").waitFor();
await page.locator("section#run").screenshot({ path: `${OUT}/12-landing-deploy-tab.png` });
step("landing operate section and deploy tab");

// 7. Mobile landing and the mobile dashboard menu.
const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, reducedMotion: "reduce" });
const m = await mobile.newPage();
await m.goto(BASE, { waitUntil: "networkidle" });
await m.screenshot({ path: `${OUT}/8-mobile-landing.png` });
await m.goto(`${BASE}/app`, { waitUntil: "networkidle" });
await m.getByRole("button", { name: "Open menu" }).click();
await m.getByRole("dialog").getByRole("link", { name: /Drafts/ }).waitFor();
step("mobile landing and slide-over menu");

await browser.close();
console.log(`screenshots written to ${OUT}`);
