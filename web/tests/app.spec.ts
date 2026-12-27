import { type Page, expect, test } from "@playwright/test";

const STORED = process.env.REPRISE_STORED === "1";

async function open(page: Page, path = "") {
  await page.goto(`./${path}`);
  if (STORED) return;
  await page.getByLabel("Read token").fill(process.env.REPRISE_READ_TOKEN ?? "test-read");
  await page.getByRole("button", { name: "Show the failures" }).click();
}

/** Share of the pixels that are clearly brighter than the background. */
async function drawn(page: Page): Promise<number> {
  const picture = await page.locator(".stage").screenshot();
  return page.evaluate(async (data) => {
    const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
    const canvas = new OffscreenCanvas(image.width, image.height);
    const context = canvas.getContext("2d")!;
    context.drawImage(image, 0, 0);
    const { data: pixels } = context.getImageData(0, 0, image.width, image.height);
    let bright = 0;
    for (let i = 0; i < pixels.length; i += 4) if (pixels[i]! + pixels[i + 1]! + pixels[i + 2]! > 200) bright++;
    return bright / (pixels.length / 4);
  }, picture.toString("base64"));
}

test("a group leads to its drives and to the replay", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await open(page);
  const groups = page.getByRole("navigation", { name: "Failures" });
  await groups.getByRole("link", { name: /Late sensor/ }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Late sensor");
  await expect(page.getByText(/laser scans came [\d.]+ s late/)).toBeVisible();
  await expect(page.getByText("Rebuilt from the recording", { exact: true })).toBeVisible();
  await expect(page.locator(".stage")).toHaveAttribute("data-state", "ready");
  await expect.poll(() => drawn(page)).toBeGreaterThan(0.02);
  expect(errors).toEqual([]);
});

test("a link opens one drive, and the back button returns", async ({ page }) => {
  await open(page, "#/drives");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("All drives");
  const rows = page.getByRole("table").getByRole("link");
  await rows.last().click();
  await expect(page).toHaveURL(/#\/drives\/[0-9a-f-]{36}$/);
  const address = page.url();
  await page.reload();
  await expect(page).toHaveURL(address);
  await expect(page.locator('tr[aria-current="true"]')).toHaveCount(1);
  await page.goBack();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("All drives");
});

test("a phone asks before it loads the replay, and nothing is too wide", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await open(page);
  await expect(page.getByRole("button", { name: "Load the replay" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("a wrong token shows no data", async ({ page }) => {
  test.skip(STORED, "the stored copy has no token");
  await page.goto("./");
  await page.getByLabel("Read token").fill("wrong");
  await page.getByRole("button", { name: "Show the failures" }).click();
  await expect(page.getByRole("alert")).toHaveText("The server does not know this token");
});

test("the rollouts show which release came back", async ({ page }) => {
  await open(page);
  await page.getByRole("link", { name: /Rollouts/ }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Rollouts");
  const faulty = page.getByRole("region", { name: "Release 2.5.0" });
  await expect(faulty.getByText("Taken back")).toBeVisible();
  await expect(faulty.getByText("Not reached")).toHaveCount(2);
  const good = page.getByRole("region", { name: "Release 2.4.0" });
  await expect(good.getByText("On all robots")).toBeVisible();
  await expect(good.getByRole("img")).toHaveCount(11);
});
