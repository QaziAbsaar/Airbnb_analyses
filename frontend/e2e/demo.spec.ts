import { expect, test } from "@playwright/test";

// Paced walkthrough recorded for the README GIF: PW_VIDEO=1 npx playwright test --project=desktop demo
test.skip(!process.env.PW_VIDEO, "README demo recording only");

test("demo: review a check-out and download the report", async ({ page }) => {
  const pause = (ms = 900) => page.waitForTimeout(ms);
  await page.goto("/");
  await page.getByLabel("Staff password").pressSequentially("e2e-pass", { delay: 70 });
  await pause(400);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator(".plaque", { hasText: "204" })).toBeVisible();
  await pause(1300);
  await page.locator(".plaque", { hasText: "204" }).click();
  await expect(page.getByRole("heading", { name: "Viewpoints" })).toBeVisible();
  await pause(1500);
  await page.getByRole("link", { name: /2 to review/ }).click();
  await expect(page.getByText("Review 2 more findings first.")).toBeVisible();
  await pause(1500);
  const lamp = page.getByRole("listitem").filter({ hasText: "Missing: bedside_lamp" });
  await lamp.getByPlaceholder(/Note/).pressSequentially("Lamp gone, checked on site", { delay: 45 });
  await pause(500);
  await lamp.getByRole("button", { name: "Confirm" }).click();
  await pause(1200);
  const stain = page.getByRole("listitem").filter({ hasText: "Damage: stain" });
  await stain.scrollIntoViewIfNeeded();
  await pause(1200);
  await stain.getByRole("button", { name: "Reject" }).click();
  await pause(1000);
  await page.evaluate(() => scrollTo({ top: 0, behavior: "smooth" }));
  await pause(1200);
  await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download report" }).click()]);
  await expect(page.getByText("Report issued. Decisions are locked.")).toBeVisible();
  await pause(2200);
});
