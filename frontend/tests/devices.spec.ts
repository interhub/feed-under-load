import { type Browser, expect, test } from "@playwright/test";

import { type DeviceSignals, emulateDevice, STRONG_DEVICE } from "./helpers";

async function openWith(browser: Browser, signals: DeviceSignals, reducedMotion: "reduce" | "no-preference") {
  const context = await browser.newContext({ reducedMotion });
  await emulateDevice(context, signals);
  const page = await context.newPage();
  const errors: string[] = [];
  // Missing picture files are expected, script errors are not
  page.on("console", (message) => {
    if (message.type() === "error" && !message.location().url.includes("/illustrations/")) {
      errors.push(message.text());
    }
  });
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/", { waitUntil: "networkidle" });
  return { context, page, errors };
}

const STRONG_CASES: [string, DeviceSignals][] = [
  ["desktop with 12 cores and 16 GB", { ...STRONG_DEVICE, cores: 12, memory: 16 }],
  ["six cores and 8 GB", { ...STRONG_DEVICE, cores: 6 }],
];

for (const [name, signals] of STRONG_CASES) {
  test(`strong device (${name}): decoration and no hydration errors`, async ({ browser }) => {
    const { context, page, errors } = await openWith(browser, signals, "no-preference");
    await expect(page.locator("html")).toHaveAttribute("data-tier", "high");
    await expect(page.getByTestId("ripples")).toBeVisible();
    expect(errors).toEqual([]);
    await context.close();
  });
}

const WEAK_CASES: [string, DeviceSignals, "reduce" | "no-preference"][] = [
  ["two cores", { ...STRONG_DEVICE, cores: 2 }, "no-preference"],
  ["five cores", { ...STRONG_DEVICE, cores: 5 }, "no-preference"],
  ["budget Android with 8 cores and 4 GB", { ...STRONG_DEVICE, memory: 4 }, "no-preference"],
  ["no memory signal", { ...STRONG_DEVICE, memory: undefined }, "no-preference"],
  ["data saver", { ...STRONG_DEVICE, saveData: true }, "no-preference"],
  ["reduced motion", STRONG_DEVICE, "reduce"],
];

for (const [name, signals, motion] of WEAK_CASES) {
  test(`weak device (${name}): no decoration and no animation`, async ({ browser }) => {
    const { context, page, errors } = await openWith(browser, signals, motion);
    await expect(page.locator("html")).toHaveAttribute("data-tier", "low");
    await expect(page.getByTestId("ripples")).toHaveCount(0);
    const transition = await page.locator(".button").first().evaluate((node) => getComputedStyle(node).transitionDuration);
    expect(transition).toBe("0s");
    expect(errors).toEqual([]);
    await context.close();
  });
}

test("server markup carries no device tier", async ({ request }) => {
  const html = await (await request.get("/")).text();
  expect(html).not.toContain('data-tier="');
  expect(html).not.toContain('class="ripples"');
});
