import { expect, test } from "@playwright/test";

import { formatDate, shorten, splitWords } from "@/lib/format";

// Pure function checks: no page and no running stack are needed
const NOW = new Date("2026-12-23T12:00:00Z");

test("a date of another year carries the year", () => {
  expect(formatDate("2025-12-23T10:00:00Z", NOW)).toBe("23 декабря 2025");
});

test("a date of this year has no year", () => {
  expect(formatDate("2026-12-23T10:00:00Z", NOW)).toBe("23 декабря");
});

test("the year is compared in the Moscow time zone", () => {
  expect(formatDate("2025-12-31T21:00:00Z", NOW)).toBe("1 января");
  expect(formatDate("2025-12-31T20:59:59Z", NOW)).toBe("31 декабря 2025");
});

test("a split keeps line breaks and a preview joins the lines", () => {
  expect(splitWords("Список:\n1. Хлеб\n2. Молоко", 4)).toEqual({ head: "Список:\n1. Хлеб\n2.", rest: "Молоко" });
  expect(shorten("Список:\n1. Хлеб\n2. Молоко", 3)).toBe("Список: 1. Хлеб…");
  expect(shorten("  Один\nдва  ", 5)).toBe("Один два");
});
