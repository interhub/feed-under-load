import { expect, test } from "@playwright/test";

import { AUTHOR_HANDLE, countFollows, prepareSubscriber } from "./helpers";

const PROFILE = `/u/${AUTHOR_HANDLE}`;
const SCRIPT_DELAY_MS = 6000;

test("without JavaScript the form subscribes and the page reloads with the new state", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const authorId = await prepareSubscriber(context, 1);
  const page = await context.newPage();
  await page.goto(PROFILE);
  await page.getByRole("button", { name: "Подписаться" }).click();
  await expect(page.getByText("Вы подписаны")).toBeVisible();
  expect(countFollows(1, authorId)).toBe("1");
  await context.close();
});

test("a click before hydration on a slow phone creates the subscription", async ({ page, context }) => {
  const authorId = await prepareSubscriber(context, 1);
  const cdp = await context.newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 6 });
  let scriptsReleased = 0;
  await page.route("**/_next/static/**/*.js", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, SCRIPT_DELAY_MS));
    scriptsReleased += 1;
    await route.continue().catch(() => {});
  });

  await page.goto(PROFILE, { waitUntil: "commit" });
  const startedAt = Date.now();
  await page.getByRole("button", { name: "Подписаться" }).click({ noWaitAfter: true });
  await expect.poll(() => countFollows(1, authorId), { timeout: 5000 }).toBe("1");
  console.log(`pre-hydration click to stored subscription: ${Date.now() - startedAt} ms`);
  expect(scriptsReleased, "no script had arrived yet").toBe(0);
  await expect(page.getByText("Вы подписаны")).toBeVisible({ timeout: 20_000 });
});

test("after hydration the state changes without a reload, a double click adds one row", async ({ page, context }) => {
  const authorId = await prepareSubscriber(context, 2);
  await page.goto(PROFILE, { waitUntil: "networkidle" });
  await page.evaluate(() => Object.assign(window, { notReloaded: true }));
  await page.getByRole("button", { name: "Подписаться" }).dblclick();
  await expect(page.getByText("Вы подписаны")).toBeVisible();
  expect(await page.evaluate(() => "notReloaded" in window)).toBe(true);
  expect(countFollows(2, authorId)).toBe("1");
});

test("the own profile has no subscribe form, other viewers and profiles keep it", async ({ page, context }) => {
  const button = page.getByRole("button", { name: "Подписаться" });
  await page.goto("/u/anna");
  await expect(button, "guest").toBeVisible();

  await prepareSubscriber(context, 1);
  await page.goto("/u/anna?subscribe=failed");
  await expect(page.getByRole("heading", { name: "Анна" })).toBeVisible();
  await expect(button, "own profile").toHaveCount(0);
  await expect(page.getByText("Не получилось подписаться.")).toHaveCount(0);
  await page.goto(PROFILE);
  await expect(button, "another profile").toBeVisible();
});

test("a guest who presses subscribe lands on the login", async ({ page }) => {
  await page.goto(PROFILE, { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Подписаться" }).click();
  await expect(page).toHaveURL(/\?login=required$/);
  await expect(page.getByText("Чтобы подписаться, сначала войдите.")).toBeVisible();
});
