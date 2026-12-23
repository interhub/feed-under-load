import { expect, type Page, test } from "@playwright/test";

import { AUTHOR_PAGE_SIZE } from "@/lib/backend";

import { AUTHOR_HANDLE, countVisibleWords } from "./helpers";

function readHrefs(page: Page, selector: string): Promise<(string | null)[]> {
  return page.locator(selector).evaluateAll((links) => links.map((link) => link.getAttribute("href")));
}

test("profile lists only the posts of its author", async ({ page }) => {
  await page.goto(`/u/${AUTHOR_HANDLE}?probe=${Date.now()}`);
  await expect(page.locator(".post-link")).toHaveCount(AUTHOR_PAGE_SIZE);
  expect(await readHrefs(page, ".post-list .meta a")).toEqual(Array(AUTHOR_PAGE_SIZE).fill(`/u/${AUTHOR_HANDLE}`));
  expect(await countVisibleWords(page)).toBeLessThanOrEqual(150);
});

test("profile pages on with the cursor button", async ({ page }) => {
  await page.goto(`/u/${AUTHOR_HANDLE}?probe=${Date.now()}`);
  const firstPage = await readHrefs(page, ".post-link");
  await page.getByRole("link", { name: "Ещё" }).click();
  await expect(page).toHaveURL(new RegExp(`/u/${AUTHOR_HANDLE}\\?cursor=`));
  await expect(page.locator(`.post-link[href="${firstPage[0]}"]`)).toHaveCount(0);
  const secondPage = await readHrefs(page, ".post-link");
  expect(secondPage.length).toBeGreaterThan(0);
  expect(secondPage.filter((href) => firstPage.includes(href))).toEqual([]);
  for (const href of await readHrefs(page, ".post-list .meta a")) {
    expect(href).toBe(`/u/${AUTHOR_HANDLE}`);
  }
});

test("an author without posts gets an empty line", async ({ page }) => {
  await page.goto(`/u/vera?probe=${Date.now()}`);
  await expect(page.getByText("Пока ни одного поста.")).toBeVisible();
  await expect(page.locator(".post-link")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Ещё" })).toHaveCount(0);
});

test.describe("without scripts", () => {
  test.use({ javaScriptEnabled: false });

  test("the author's posts are still listed", async ({ page }) => {
    await page.goto(`/u/${AUTHOR_HANDLE}?probe=${Date.now()}`);
    await expect(page.locator(".post-link")).toHaveCount(AUTHOR_PAGE_SIZE);
  });
});
