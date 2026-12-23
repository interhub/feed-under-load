import { expect, test } from "@playwright/test";

import { AUTHOR_HANDLE, emulateDevice, freshQuery, STRONG_DEVICE } from "./helpers";

const CONTENT = ".post-list li, .comment-list li, .post, .hero h1, .hero p, .button";

test.use({ viewport: { width: 390, height: 844 } });

for (const path of ["/", "/posts/40", `/u/${AUTHOR_HANDLE}`]) {
  test(`on a phone the decoration covers no content on ${path}`, async ({ page, context }) => {
    await emulateDevice(context, STRONG_DEVICE);
    // A fresh address skips the shared cache, which may hold a page of an earlier build
    await page.goto(`${path}?${freshQuery()}`, { waitUntil: "networkidle" });
    await expect(page.locator("html")).toHaveAttribute("data-tier", "high");
    await expect(page.getByTestId("ripples")).toHaveCount(1);
    await expect(page.locator(".post-list li, .comment-list li").first()).toBeVisible();

    // The decoration is fixed, so every block is checked where it comes closest to it
    const covered = await page.evaluate((selector) => {
      const decoration = document.querySelector(".ripples");
      return Array.from(document.querySelectorAll(selector))
        .filter((node) => {
          node.scrollIntoView({ block: "end" });
          const a = decoration?.getBoundingClientRect();
          const b = node.getBoundingClientRect();
          if (!a || a.width === 0) {
            return false;
          }
          return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
        })
        .map((node) => node.textContent?.slice(0, 40));
    }, CONTENT);
    expect(covered).toEqual([]);
  });
}
