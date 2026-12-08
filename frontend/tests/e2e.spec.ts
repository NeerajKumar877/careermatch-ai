import { expect, test } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SCREENSHOT_DIR = path.resolve(__dirname, "..", "..", "docs", "screenshots");

test("CareerMatch AI end-to-end workflows and screenshot capture", async ({ page }) => {
  const consoleErrors: string[] = [];
  page.on("pageerror", (err) => consoleErrors.push(err.message));

  // 1. Discover Jobs (desktop)
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Discover Opportunities" })).toBeVisible();
  await expect(page.locator("ul li button").first()).toBeVisible();

  // Search for Python backend internship
  await page.getByLabel("Search jobs with natural language or keywords").fill("Python backend internship");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  // The first semantic query may wait for SentenceTransformers to load its cached model.
  await expect(page.getByText(/^\d+ results$/i)).toBeVisible({ timeout: 20_000 });
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-discover-desktop.png"), fullPage: false });

  // Save a job and verify persistence across reload
  const saveBtn = page.getByRole("button", { name: /^Save /i }).first();
  await expect(saveBtn).toBeVisible();
  await saveBtn.click();
  await expect(page.getByRole("button", { name: /^Unsave /i }).first()).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: /^Unsave /i }).first()).toBeVisible({ timeout: 20_000 });

  // 2. Career Assistant (Deterministic Tool Runner + real DB records)
  await page.getByRole("link", { name: "Career Assistant" }).click();
  await expect(page.getByRole("heading", { name: "Career Assistant" })).toBeVisible();
  await page.getByLabel("Ask Career Assistant").fill("Find backend engineering internships requiring Python and SQL.");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("CareerMatch Answer").first()).toBeVisible({ timeout: 20_000 });
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-career-assistant.png"), fullPage: false });

  // 3. Saved Jobs & Applications
  await page.getByRole("link", { name: "Saved Jobs" }).click();
  await expect(page.getByRole("heading", { name: "Saved Jobs" })).toBeVisible();

  // 4. Profile update affects ranking
  await page.getByRole("link", { name: "My Profile" }).click();
  await expect(page.getByRole("heading", { name: "My Profile" })).toBeVisible();
  await page.getByRole("button", { name: "Save Profile" }).click();
  await expect(page.getByRole("status")).toBeVisible();

  // 5. Preferences & Persistent Memory
  await page.getByRole("link", { name: "Preferences" }).click();
  await expect(page.getByRole("heading", { name: /Preferences & Persistent Memory/i })).toBeVisible();

  // 6. Search Playground
  await page.getByRole("link", { name: "Search Playground" }).click();
  await expect(page.getByRole("heading", { name: /Retrieval & Ranking Playground/i })).toBeVisible();
  await page.getByRole("button", { name: "Execute Pipeline" }).click();
  await expect(page.getByText("Pipeline Execution")).toBeVisible({ timeout: 20_000 });
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-search-playground.png"), fullPage: false });

  // 7. Evaluation Dashboard
  await page.getByRole("link", { name: "Evaluation" }).click();
  await expect(page.getByRole("heading", { name: "Evaluation Dashboard" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "0.9245" })).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-evaluation-dashboard.png"), fullPage: false });

  // 8. System Status
  await page.getByRole("link", { name: "System Status" }).click();
  await expect(page.getByRole("heading", { name: "System Status" })).toBeVisible();
  await expect(page.getByText("connected")).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05-system-status.png"), fullPage: false });

  // 9. Command Palette (Ctrl+K)
  await page.keyboard.press("Control+k");
  await expect(page.getByLabel("Command palette search")).toBeVisible();
  await page.keyboard.press("Escape");

  // 10. Mobile layout check
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Open navigation menu" })).toBeVisible();
  await expect(page.locator('[aria-label="Search results"] ul li').first()).toBeVisible({ timeout: 20_000 });
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "06-discover-mobile.png"), fullPage: false });

  expect(consoleErrors).toEqual([]);
});
