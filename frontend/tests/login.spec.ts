import { expect, test } from "@playwright/test";

import { compose } from "./helpers";

test("a demo login signs in the user with the pressed handle", async ({ page, context }) => {
  await page.goto("/");
  const button = page.getByRole("button", { name: "Борис" });
  await expect(button).toHaveAttribute("name", "handle");
  await expect(button).toHaveAttribute("value", "boris");
  await button.click();
  await expect(page).toHaveURL(/\/feed$/);
  const { id } = (await (await context.request.get("/api/users/boris")).json()) as { id: number };
  const [session] = await context.cookies();
  expect(Buffer.from(session?.value.split(".")[0] ?? "", "base64url").toString()).toBe(String(id));
});

for (const [name, down, up] of [
  ["slow", "pause", "unpause"],
  ["stopped", "stop", "start"],
] as const) {
  for (const javaScriptEnabled of [true, false]) {
    const mode = javaScriptEnabled ? "with" : "without";
    test(`login with a ${name} backend ${mode} scripts shows the unavailable page`, async ({ browser }) => {
      const context = await browser.newContext({ javaScriptEnabled });
      const page = await context.newPage();
      await page.goto("/", { waitUntil: "networkidle" });
      compose([down, "backend"]);
      try {
        await page.getByRole("button", { name: "Анна" }).click();
        await expect(page.getByRole("heading", { name: "Сервер не ответил" })).toBeVisible();
      } finally {
        compose([up, "backend"]);
        // A paused container stays "unhealthy" until its next check, and "up --wait" fails on that
        await expect
          .poll(() => compose(["ps", "--format", "{{.Health}}", "backend"]).trim(), { timeout: 60_000 })
          .toBe("healthy");
        await context.close();
      }
    });
  }
}
