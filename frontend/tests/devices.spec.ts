import { type Browser, expect, type Page, test } from "@playwright/test";

import { type DeviceSignals, emulateDevice, STRONG_DEVICE } from "./helpers";

async function openWith(browser: Browser, signals: DeviceSignals, reducedMotion: "reduce" | "no-preference") {
  const context = await browser.newContext({ reducedMotion });
  await emulateDevice(context, signals);
  const page = await context.newPage();
  const errors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") {
      errors.push(message.text());
    }
  });
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/", { waitUntil: "networkidle" });
  return { context, page, errors };
}

function countPhotoAnimations(page: Page): Promise<number> {
  return page.locator("[data-drift] img").evaluate((image) => image.getAnimations().length);
}

const STRONG_CASES: [string, DeviceSignals][] = [
  ["desktop with 12 cores and 16 GB", { ...STRONG_DEVICE, cores: 12, memory: 16 }],
  ["six cores and 8 GB", { ...STRONG_DEVICE, cores: 6 }],
];

for (const [name, signals] of STRONG_CASES) {
  test(`strong device (${name}): the opening photo moves, no hydration errors`, async ({ browser }) => {
    const { context, page, errors } = await openWith(browser, signals, "no-preference");
    await expect(page.locator("html")).toHaveAttribute("data-tier", "high");
    await expect(page.locator("[data-drift]")).toHaveAttribute("data-drift", "running");
    expect(await countPhotoAnimations(page)).toBe(1);
    expect(errors).toEqual([]);
    await context.close();
  });
}

type LightCase = { signals: DeviceSignals; reducedMotion?: "reduce"; isWeak?: boolean };

const LIGHT_CASES: [string, LightCase][] = [
  ["two cores", { signals: { ...STRONG_DEVICE, cores: 2 }, isWeak: true }],
  ["five cores", { signals: { ...STRONG_DEVICE, cores: 5 } }],
  ["budget Android with 8 cores and 4 GB", { signals: { ...STRONG_DEVICE, memory: 4 } }],
  ["old Android with 2 GB", { signals: { ...STRONG_DEVICE, memory: 2 }, isWeak: true }],
  ["no memory signal", { signals: { ...STRONG_DEVICE, memory: undefined } }],
  ["data saver", { signals: { ...STRONG_DEVICE, saveData: true }, isWeak: true }],
  ["reduced motion", { signals: STRONG_DEVICE, reducedMotion: "reduce" }],
];

for (const [name, { signals, reducedMotion, isWeak = false }] of LIGHT_CASES) {
  test(`light version (${name}): the opening photo stands still, short motion follows the settings`, async ({ browser }) => {
    const { context, page, errors } = await openWith(browser, signals, reducedMotion ?? "no-preference");
    const root = page.locator("html");
    await expect(root).toHaveAttribute("data-tier", "low");
    await expect(page.locator("[data-drift]")).toHaveAttribute("data-drift", "");
    expect(await countPhotoAnimations(page)).toBe(0);
    if (isWeak) {
      await expect(root).toHaveAttribute("data-motion-level", "low");
    } else {
      await expect(root).not.toHaveAttribute("data-motion-level");
    }
    const transition = await page.locator(".button").first().evaluate((node) => getComputedStyle(node).transitionDuration);
    expect(transition).toBe(reducedMotion ? "0s" : "0.14s, 0.18s");
    expect(errors).toEqual([]);
    await context.close();
  });
}

test("server markup carries no device tier", async ({ request }) => {
  const html = await (await request.get("/")).text();
  expect(html).not.toContain('data-tier="');
  expect(html).toContain('data-drift=""');
});
