import { expect, test } from "@playwright/test";

import { freshQuery } from "./helpers";

// The HTML of "/" is shared from the nginx cache; a fresh address renders the current build
const freshHome = () => `/?${freshQuery()}`;
const OPENING_PHOTO = ".still img";

test("a phone downloads a capped opening photo at once", async ({ browser, request }) => {
  const post = (await (await request.get("/api/posts/40")).json()) as { media_url: string };
  const name = /^\/photos\/([a-z0-9-]+)-1600\.webp$/.exec(post.media_url)?.[1];
  expect(name, post.media_url).toBeDefined();

  for (const [deviceScaleFactor, width] of [[1, 640], [3, 960]] as const) {
    const context = await browser.newContext({ viewport: { width: 360, height: 740 }, deviceScaleFactor });
    const page = await context.newPage();
    await page.goto(`/posts/40?${freshQuery()}`);
    const photo = page.locator(OPENING_PHOTO);
    await expect(photo).toHaveAttribute("loading", "eager");
    await expect(photo).toHaveAttribute("fetchpriority", "high");
    await expect(photo).toHaveAttribute("width", "1600");
    await expect(photo).toHaveAttribute("alt", "");
    await expect.poll(() => photo.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
    expect(await photo.evaluate((image: HTMLImageElement) => new URL(image.currentSrc).pathname)).toBe(
      `/photos/${name}-${width}.webp`,
    );
    await context.close();
  }
});

test("every post in a list has a photo that opens the post, the small ones stand on the left", async ({ page }) => {
  for (const [viewport, firstSmall] of [[360, 1], [1280, 2]] as const) {
    await page.setViewportSize({ width: viewport, height: 800 });
    await page.goto(freshHome());
    const items = page.locator(".post-list li");
    expect(await page.locator(".post-list .post-photo img[loading=lazy][sizes][srcset]").count()).toBe(await items.count());
    const photo = await items.nth(firstSmall).locator(".post-photo").boundingBox();
    const text = await items.nth(firstSmall).locator(".post-text").boundingBox();
    expect((photo?.x ?? 0) + (photo?.width ?? 0)).toBeLessThan(text?.x ?? 0);
  }
  const first = page.locator(".post-list li").first();
  const href = await first.locator(".post-link").getAttribute("href");
  // The link of the post covers the whole card, so the pointer goes to the place of the photo
  await first.scrollIntoViewIfNeeded();
  const target = await first.locator(".post-photo").boundingBox();
  await page.mouse.click((target?.x ?? 0) + (target?.width ?? 0) / 2, (target?.y ?? 0) + (target?.height ?? 0) / 2);
  await expect(page).toHaveURL(new RegExp(`${href}$`));
});

test("photo files are kept by nginx and by the browser", async ({ request }) => {
  await request.get("/photos/piano-640.webp");
  const response = await request.get("/photos/piano-640.webp");
  expect(response.headers()["cache-control"]).toBe("public, max-age=2592000");
  expect(response.headers()["x-cache-status"]).toBe("HIT");
});

test("a file that fails before hydration leaves the plain frame, not a broken picture", async ({ page }) => {
  await page.route("**/photos/*.webp", (route) => route.abort());
  await page.route("**/_next/static/**/*.js", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route.continue().catch(() => {});
  });
  await page.goto(freshHome(), { waitUntil: "commit" });
  const photo = page.locator(OPENING_PHOTO);
  await expect(photo).toHaveJSProperty("hidden", true, { timeout: 15_000 });
  await expect(photo).toBeHidden();
  await expect(page.locator(".still")).toBeVisible();
});
