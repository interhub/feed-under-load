import { type BrowserContext, expect, type Page, test } from "@playwright/test";

import { AUTHOR_HANDLE, emulateDevice, prepareSubscriber, STRONG_DEVICE } from "./helpers";

const PROFILE = `/u/${AUTHOR_HANDLE}`;
const SUBSCRIBER_ID = 2;
/** Longer than the entrance of the label at 60 frames a second. */
const WATCHED_FRAMES = 30;

type Sighting = { frames: number; hasMoved: boolean };
type Watched = { sightings: Sighting[]; mostAnimations: number; startedByScripts: number };

/** Looks at the page in every frame: each "Вы подписаны" that was shown, the most animations at once, the calls of animate. */
async function watchMotion(context: BrowserContext): Promise<void> {
  await context.addInitScript(() => {
    const watched: Watched = { sightings: [], mostAnimations: 0, startedByScripts: 0 };
    const animate = Element.prototype.animate;
    Element.prototype.animate = function (...args) {
      watched.startedByScripts += 1;
      return animate.apply(this, args);
    };
    let label: Element | null = null;
    const look = () => {
      const current = document.querySelector(".subscribed");
      if (current && current !== label) {
        watched.sightings.push({ frames: 0, hasMoved: false });
      }
      label = current;
      const sighting = watched.sightings.at(-1);
      if (current && sighting) {
        sighting.frames += 1;
        sighting.hasMoved ||= current.getAnimations().length > 0;
      }
      watched.mostAnimations = Math.max(watched.mostAnimations, document.getAnimations().length);
      requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
    Object.assign(window, { watched });
  });
}

function readWatched(page: Page): Promise<Watched> {
  return page.evaluate(() => (window as unknown as { watched: Watched }).watched);
}

async function readLabelMoves(page: Page, labels: number): Promise<boolean[]> {
  await expect(page.getByText("Вы подписаны")).toBeVisible();
  await expect
    .poll(async () => {
      const { sightings } = await readWatched(page);
      return sightings.length === labels && (sightings.at(-1)?.frames ?? 0) >= WATCHED_FRAMES;
    })
    .toBe(true);
  return (await readWatched(page)).sightings.map((sighting) => sighting.hasMoved);
}

test("the subscribed label moves after the click and stands still on a load and on a client navigation", async ({
  page,
  context,
}) => {
  await watchMotion(context);
  await prepareSubscriber(context, SUBSCRIBER_ID);
  await page.goto(PROFILE, { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Подписаться" }).click();
  expect(await readLabelMoves(page, 1), "after the click").toEqual([true]);

  await page.reload({ waitUntil: "networkidle" });
  expect(await readLabelMoves(page, 1), "full load").toEqual([false]);

  await page.locator(".post-link").first().click();
  await page.getByRole("link", { name: "Страница автора" }).click();
  await expect(page).toHaveURL(new RegExp(`${PROFILE}$`));
  expect(await readLabelMoves(page, 2), "client navigation").toEqual([false, false]);
});

test("with reduced motion no block is hidden and nothing is animated", async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: "reduce" });
  await watchMotion(context);
  await prepareSubscriber(context, SUBSCRIBER_ID);
  const page = await context.newPage();
  await page.goto(PROFILE, { waitUntil: "networkidle" });
  const stagger = await page.evaluate(() =>
    getComputedStyle(document.documentElement).getPropertyValue("--motion-stagger"),
  );
  expect(Number.parseFloat(stagger)).toBe(0);
  await page.locator("footer").scrollIntoViewIfNeeded();
  await page.getByRole("button", { name: "Подписаться" }).click();
  expect(await readLabelMoves(page, 1)).toEqual([false]);
  const { mostAnimations, startedByScripts } = await readWatched(page);
  expect(mostAnimations).toBe(0);
  expect(startedByScripts).toBe(0);
  await context.close();
});

const BROKEN_BROWSERS: [string, () => void][] = [
  ["no IntersectionObserver", () => Reflect.deleteProperty(window, "IntersectionObserver")],
  ["no element.animate", () => Reflect.deleteProperty(Element.prototype, "animate")],
  [
    "an exception after the first hidden block",
    () => {
      const animate = Element.prototype.animate;
      let calls = 0;
      Element.prototype.animate = function (...args) {
        calls += 1;
        if (calls > 1) {
          throw new Error("animate failed");
        }
        return animate.apply(this, args);
      };
    },
  ],
];

for (const [name, breakBrowser] of BROKEN_BROWSERS) {
  test(`content stays visible (${name})`, async ({ page, context }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await emulateDevice(context, STRONG_DEVICE);
    await context.addInitScript(breakBrowser);
    await prepareSubscriber(context, SUBSCRIBER_ID);
    for (const path of ["/", PROFILE]) {
      await page.goto(path, { waitUntil: "networkidle" });
      const blocks = page.locator('[data-motion~="reveal"]');
      await expect(blocks.last()).toBeAttached();
      const opacities = await blocks.evaluateAll((nodes) => nodes.map((node) => getComputedStyle(node).opacity));
      expect(new Set(opacities), path).toEqual(new Set(["1"]));
    }
    await page.getByRole("button", { name: "Подписаться" }).click();
    await expect(page.getByText("Вы подписаны")).toBeVisible();
    expect(errors).toEqual([]);
  });
}
