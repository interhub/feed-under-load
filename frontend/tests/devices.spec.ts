import { type Browser, expect, test } from "@playwright/test";

type Signals = { cores: number; memory?: number; saveData: boolean };

async function openWith(browser: Browser, signals: Signals, reducedMotion: "reduce" | "no-preference") {
  const context = await browser.newContext({ reducedMotion });
  await context.addInitScript(({ cores, memory, saveData }) => {
    Object.defineProperty(navigator, "hardwareConcurrency", { get: () => cores });
    Object.defineProperty(navigator, "deviceMemory", { get: () => memory });
    Object.defineProperty(navigator, "connection", { get: () => ({ saveData }) });
  }, signals);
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

const STRONG: Signals = { cores: 8, memory: 8, saveData: false };

test("a strong device gets the decoration and no hydration errors", async ({ browser }) => {
  const { context, page, errors } = await openWith(browser, STRONG, "no-preference");
  await expect(page.locator("html")).toHaveAttribute("data-tier", "high");
  await expect(page.getByTestId("ripples")).toBeVisible();
  expect(errors).toEqual([]);
  await context.close();
});

const WEAK_CASES: [string, Signals, "reduce" | "no-preference"][] = [
  ["two cores", { ...STRONG, cores: 2 }, "no-preference"],
  ["no memory signal", { ...STRONG, memory: undefined }, "no-preference"],
  ["data saver", { ...STRONG, saveData: true }, "no-preference"],
  ["reduced motion", STRONG, "reduce"],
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
