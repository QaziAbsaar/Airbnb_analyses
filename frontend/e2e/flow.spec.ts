import { expect, test, type Page } from "@playwright/test";

async function signIn(page: Page, path = "/") {
  await page.goto(path);
  await expect(page).toHaveURL(/\/login\?next=/);
  await page.getByLabel("Staff password").fill("e2e-pass");
  await page.getByRole("button", { name: "Sign in" }).click();
}

test.describe.configure({ mode: "serial" });

test("wrong password is explained", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Staff password").fill("nope");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("That password is not right.", { exact: false })).toBeVisible();
});

test("review findings, then download the locked report", async ({ page }, info) => {
  const n = info.project.name === "phone" ? 2 : 1;
  await signIn(page, `/rooms/${n}`);
  await expect(page).toHaveURL(new RegExp(`/rooms/${n}$`)); // came back to where the session expired
  await expect(page.locator(".plaque", { hasText: n === 1 ? "204" : "205" })).toBeVisible();
  await page.screenshot({ path: `test-results/room-${info.project.name}.png`, fullPage: true });
  await page.getByRole("link", { name: /2 to review/ }).click();

  const download = page.getByRole("button", { name: "Download report" });
  await expect(download).toBeDisabled();
  await expect(page.getByText("Review 2 more findings first.")).toBeVisible();
  await page.screenshot({ path: `test-results/review-${info.project.name}.png`, fullPage: true });

  const lamp = page.getByRole("listitem").filter({ hasText: "Missing: bedside_lamp" });
  await lamp.getByPlaceholder(/Note/).fill("Lamp gone, checked on site");
  await lamp.getByRole("button", { name: "Confirm" }).click();
  await expect(lamp.getByText("Confirmed")).toBeVisible();
  await page.getByRole("listitem").filter({ hasText: "Damage: stain" }).getByRole("button", { name: "Reject" }).click();

  await expect(download).toBeEnabled();
  const [file] = await Promise.all([page.waitForEvent("download"), download.click()]);
  expect(file.suggestedFilename()).toBe(`inspection-${n}.pdf`);
  await expect(page.getByText("Report issued. Decisions are locked.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Confirm" })).toHaveCount(0);
});

test("record a video with the camera and see which views need re-recording", async ({ page }, info) => {
  test.skip(info.project.name === "phone", "one camera run is enough");
  await signIn(page, "/rooms/1/capture?stage=before");
  await expect(page.getByText("bed", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Start recording" }).click();
  await expect(page.getByText(/Recording 0:0/)).toBeVisible();
  await page.getByRole("button", { name: "Done with bed" }).click();
  await page.waitForTimeout(3000);
  await page.getByRole("button", { name: /Stop and upload/ }).click();
  await expect(page).toHaveURL(/\/inspections\/\d+$/, { timeout: 30_000 });
  // Chrome's fake camera shows a test pattern, so no view matches the room photos.
  await expect(page.getByText("No clear frame for: bed, desk")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole("link", { name: "Record before video again" })).toBeVisible();
});

test("leaving mid-recording discards it instead of uploading a partial video", async ({ page }, info) => {
  test.skip(info.project.name === "phone", "one camera run is enough");
  await signIn(page, "/rooms/1/capture?stage=after");
  await expect(page.getByRole("button", { name: "Start recording" })).toBeEnabled(); // signed in, camera live
  const count = async () => (await (await page.request.get("/api/rooms/1/inspections")).json()).length as number;
  const before = await count();
  expect(before).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Start recording" }).click();
  await expect(page.getByText(/Recording 0:0/)).toBeVisible();
  page.once("dialog", (d) => d.accept()); // leave-page warning while recording
  await page.getByRole("link", { name: "Back to 204" }).click();
  await expect(page).toHaveURL(/\/rooms\/1$/);
  await page.waitForTimeout(3000);
  await expect(page).toHaveURL(/\/rooms\/1$/);
  expect(await count()).toBe(before);
});

test("a failed upload keeps the recording for another try", async ({ page }, info) => {
  test.skip(info.project.name === "phone", "one camera run is enough");
  await signIn(page, "/rooms/1/capture?stage=after");
  let calls = 0;
  await page.route("**/api/rooms/1/inspections", (route) =>
    route.request().method() === "POST" && calls++ === 0
      ? route.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"job queue unavailable; retry later"}' })
      : route.continue());
  await page.getByRole("button", { name: "Start recording" }).click();
  await page.waitForTimeout(2000);
  await page.getByRole("button", { name: /Stop and upload/ }).click();
  await expect(page.getByText("job queue unavailable; retry later")).toBeVisible();
  await page.getByRole("button", { name: "Retry upload" }).click();
  await expect(page).toHaveURL(/\/inspections\/\d+$/);
});
