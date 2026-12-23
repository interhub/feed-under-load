import { expect, test } from "@playwright/test";

import { freshQuery } from "./helpers";

// A stand-in picture large enough to keep a non-zero natural width at any density
const PICTURE = {
  body: '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="720"><rect width="960" height="720" fill="#efe5d3"/></svg>',
  contentType: "image/svg+xml",
};
const HERO = ".hero .picture img";

// The HTML of "/" is shared from the nginx cache; a fresh address renders the current build
const freshHome = () => `/?${freshQuery()}`;

test("post media offers picsum widths and a phone downloads the narrow one", async ({ browser, request }) => {
  const post = (await (await request.get("/api/posts/40")).json()) as { media_url: string };
  const match = /^https:\/\/picsum\.photos\/seed\/([^/]+)\/800\/600$/.exec(post.media_url);
  expect(match, post.media_url).not.toBeNull();
  const base = `https://picsum.photos/seed/${match?.[1]}`;

  const context = await browser.newContext({ viewport: { width: 360, height: 740 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  await page.route("https://picsum.photos/**", (route) => route.fulfill(PICTURE));
  await page.goto(`/posts/40?${freshQuery()}`);
  const media = page.locator(".post .picture img");
  await expect(media).toHaveAttribute(
    "srcset",
    `${base}/360/270 360w, ${base}/640/480 640w, ${base}/960/720 960w`,
  );
  await expect(media).toHaveAttribute("sizes", "(max-width: 42.5rem) calc(100vw - 2.5rem), 40rem");
  await expect(media).toHaveAttribute("width", "640");
  await expect(media).toHaveAttribute("height", "480");
  await expect(media).toHaveAttribute("loading", "lazy");
  await expect(media).toHaveAttribute("decoding", "async");
  await expect(media).toHaveAttribute("alt", "");

  await media.scrollIntoViewIfNeeded();
  await expect.poll(() => media.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  expect(await media.evaluate((image: HTMLImageElement) => image.currentSrc)).toBe(`${base}/360/270`);
  await context.close();
});

test("every post in a list has a small photo on the left that opens the post", async ({ page }) => {
  await page.route("https://picsum.photos/**", (route) => route.fulfill(PICTURE));
  for (const [width, thumbWidth] of [[360, 88], [1280, 120]] as const) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto(freshHome());
    const items = page.locator(".post-list li");
    expect(await page.locator(".post-list .post-thumb img").count()).toBe(await items.count());
    const thumb = await items.first().locator(".post-thumb").boundingBox();
    const text = await items.first().locator("article").boundingBox();
    expect(thumb?.width).toBeCloseTo(thumbWidth, 0);
    expect((thumb?.x ?? 0) + (thumb?.width ?? 0)).toBeLessThan(text?.x ?? 0);
  }
  const first = page.locator(".post-list li").first();
  const href = await first.locator(".post-link").getAttribute("href");
  await first.locator(".post-thumb").click();
  await expect(page).toHaveURL(new RegExp(`${href}$`));
});

test("illustrations offer three widths with sizes", async ({ page }) => {
  await page.goto(freshHome());
  const hero = page.locator(HERO);
  await expect(hero).toHaveAttribute(
    "srcset",
    "/illustrations/hero-220.webp 220w, /illustrations/hero-440.webp 440w, /illustrations/hero-880.webp 880w",
  );
  await expect(hero).toHaveAttribute("sizes", "(max-width: 480px) calc(100vw - 2.5rem), 440px");
  await expect(hero).toHaveAttribute("width", "440");
  await expect(hero).toHaveAttribute("height", "330");
  await expect(hero).toHaveAttribute("decoding", "async");
});

test("a present illustration file is shown over the blot", async ({ page }) => {
  await page.route("**/illustrations/*.webp", (route) => route.fulfill(PICTURE));
  await page.goto(freshHome());
  const hero = page.locator(HERO);
  await expect(hero).toBeVisible();
  await expect(hero).toHaveJSProperty("hidden", false);
  await expect.poll(() => hero.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
});

test("a file that fails before hydration leaves the blot, not a broken picture", async ({ page }) => {
  await page.route("**/illustrations/*.webp", (route) => route.abort());
  let scriptsReleased = 0;
  await page.route("**/_next/static/**/*.js", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    scriptsReleased += 1;
    await route.continue().catch(() => {});
  });
  await page.goto(freshHome(), { waitUntil: "commit" });
  const hero = page.locator(HERO);
  await expect.poll(() => hero.evaluate((image: HTMLImageElement) => image.complete)).toBe(true);
  expect(scriptsReleased, "the file failed before any script arrived").toBe(0);
  // The picture stays in the page and only hides itself once the scripts run
  await expect(hero).toHaveJSProperty("hidden", true, { timeout: 15_000 });
  await expect(hero).toHaveCount(1);
  await expect(hero).toBeHidden();
  await expect(page.locator(".hero .picture.blot")).toBeVisible();
});

test("a file that fails after hydration leaves the blot, not a broken picture", async ({ page }) => {
  await page.route("**/illustrations/*.webp", (route) => route.abort());
  await page.route("**/api/posts/*/comments", (route) =>
    route.fulfill({ body: '{"status":"unavailable","items":[]}', contentType: "application/json" }),
  );
  await page.goto(`/posts/38?${freshQuery()}`);
  await expect(page.getByText("Комментарии загрузим позже.")).toBeVisible();
  const picture = page.locator(".comments-later .picture img");
  await expect(picture).toHaveJSProperty("hidden", true);
  await expect(picture).toBeHidden();
  await expect(page.locator(".comments-later .picture.blot")).toBeVisible();
});
