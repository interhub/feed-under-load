import { expect, test } from "@playwright/test";

import { bindShortWords, formatDate, formatFollowers, previewTitle, shorten, splitWords } from "@/lib/format";

// Pure function checks: no page and no running stack are needed
const NOW = new Date("2026-12-23T12:00:00Z");

test("a date of another year carries the year", () => {
  expect(formatDate("2025-12-23T10:00:00Z", NOW)).toBe("23 декабря 2025");
});

test("a date of this year has no year", () => {
  expect(formatDate("2026-12-20T10:00:00Z", NOW)).toBe("20 декабря");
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

test("today and yesterday carry the Moscow time", () => {
  expect(formatDate("2026-12-23T16:56:00Z", NOW)).toBe("сегодня, 19:56");
  expect(formatDate("2026-12-23T06:05:00Z", NOW)).toBe("сегодня, 09:05");
  expect(formatDate("2026-12-22T16:56:00Z", NOW)).toBe("вчера, 19:56");
  expect(formatDate("2026-12-21T16:56:00Z", NOW)).toBe("21 декабря");
});

test("the day changes at Moscow midnight, also across the new year", () => {
  const afterMidnight = new Date("2026-12-23T21:01:00Z");
  expect(formatDate("2026-12-23T20:59:00Z", afterMidnight)).toBe("вчера, 23:59");
  expect(formatDate("2026-12-23T21:00:00Z", afterMidnight)).toBe("сегодня, 00:00");
  const beforeMidnight = new Date("2026-12-23T20:59:00Z");
  expect(formatDate("2026-12-22T21:00:00Z", beforeMidnight)).toBe("сегодня, 00:00");
  const newYear = new Date("2027-01-01T09:00:00Z");
  expect(formatDate("2026-12-31T18:00:00Z", newYear)).toBe("вчера, 21:00");
  expect(formatDate("2026-12-30T18:00:00Z", newYear)).toBe("30 декабря 2026");
});

test("followers are counted with the Russian plural forms", () => {
  const grouped = new Intl.NumberFormat("ru-RU").format(15003);
  expect(formatFollowers(1)).toBe("1 подписчик");
  expect(formatFollowers(3)).toBe("3 подписчика");
  expect(formatFollowers(11)).toBe("11 подписчиков");
  expect(formatFollowers(15003)).toBe(`${grouped} подписчика`);
  expect(formatFollowers(0)).toBe("0 подписчиков");
});

test("a preview title is the first line cut to 14 words", () => {
  const words = Array.from({ length: 20 }, (_, index) => `слово${index + 1}`);
  expect(previewTitle(words.join(" "))).toBe(`${words.slice(0, 14).join(" ")}…`);
  expect(previewTitle("\n  \r\nДом у реки\r\nВторая строка")).toBe("Дом у\u00a0реки");
  expect(previewTitle("")).toBe("");
});

test("short words are bound to the next word", () => {
  expect(bindShortWords("и в доме")).toBe("и\u00a0в\u00a0доме");
  expect(bindShortWords("«Не спим» (на крыше) [о нас]")).toBe("«Не\u00a0спим» (на\u00a0крыше) [о\u00a0нас]");
  expect(bindShortWords("Ёж и\nон\u00a0из-за дома, to go")).toBe("Ёж\u00a0и\nон\u00a0из-за дома, to go");
  expect(bindShortWords("а\u00a0в доме")).toBe("а\u00a0в\u00a0доме");
});
