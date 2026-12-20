// Captures README screenshots from the running demo (make demo) with headless Chromium.
import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const BASE = process.env.WEB_URL ?? "http://localhost:3301";
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../docs");

async function ask(page, question, mode = "answer") {
  await page.goto(BASE, { waitUntil: "networkidle" });
  if (mode === "draft") await page.getByRole("button", { name: "Draft a reply" }).click();
  await page.getByLabel(mode === "draft" ? "Customer message" : "Question").fill(question);
  await page.getByRole("button", { name: mode === "draft" ? "Draft reply" : "Ask", exact: true }).click();
  await page.getByRole("heading", { name: "Trace" }).waitFor();
}

// CHROMIUM_PATH lets you reuse an already installed Chromium instead of "npx playwright install".
const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH || undefined });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 2 });
await mkdir(OUT, { recursive: true });

// 1. Grounded answer with a clicked citation and the trace panel.
await ask(page, "Our webhook signature never matches even though we use the right secret. What is the usual cause?");
await page.locator("main p button").nth(1).click();
await page.screenshot({ path: `${OUT}/1-answer-citations-trace.png`, fullPage: true });

// 2. Out-of-scope question: the guard escalates instead of guessing.
await ask(page, "Can my clients pay invoices with PayPal?");
await page.getByPlaceholder("Note for tier 2 (optional)").fill("Customer asks about PayPal. Not in docs, product to confirm.");
await page.getByRole("button", { name: "Escalate to tier 2" }).click();
await page.getByText("Queued for tier 2").waitFor();
await page.screenshot({ path: `${OUT}/2-escalate.png`, fullPage: true });

// 3. Draft reply mode: PII in the customer message is redacted, agent approves.
await ask(
  page,
  "Hi, this is Sam (sam.okafor@brightlane.example, 212-555-0187). My client's invoice link says expired after two days. How long are the links supposed to work?",
  "draft",
);
await page.getByRole("button", { name: "Approve and copy" }).click();
await page.getByText("Nothing was sent automatically").waitFor();
await page.screenshot({ path: `${OUT}/3-draft-approval.png`, fullPage: true });

// 4. Eval results with the seeded bug columns.
await page.goto(`${BASE}/evals`, { waitUntil: "networkidle" });
await page.getByRole("heading", { name: "Eval results" }).waitFor();
await page.screenshot({ path: `${OUT}/4-evals.png`, fullPage: true });

await browser.close();
console.log(`screenshots written to ${OUT}`);
