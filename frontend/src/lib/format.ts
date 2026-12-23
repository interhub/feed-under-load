const TIME_ZONE = "Europe/Moscow";
const DATE_FORMAT = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long", timeZone: TIME_ZONE });
const TIME_FORMAT = new Intl.DateTimeFormat("ru-RU", {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: TIME_ZONE,
});
// "en-US" gives the bare number: "ru-RU" appends "г." to the year
const YEAR_FORMAT = new Intl.DateTimeFormat("en-US", { year: "numeric", timeZone: TIME_ZONE });
const DAY_KEY_FORMAT = new Intl.DateTimeFormat("en-US", {
  year: "numeric",
  month: "numeric",
  day: "numeric",
  timeZone: TIME_ZONE,
});
// Moscow has no clock changes, so the previous calendar day is always 24 hours back
const DAY_MS = 24 * 60 * 60 * 1000;

const NUMBER_FORMAT = new Intl.NumberFormat("ru-RU");
const PLURAL_RULES = new Intl.PluralRules("ru-RU");

const PREVIEW_TITLE_WORDS = 14;
const NO_BREAK_SPACE = "\u00a0";
// A run of one or two letter words at the start, after a space, « or a bracket; no lookbehind for old Safari
const SHORT_WORDS_PATTERN = /(^|[\s«([{])([а-яё]{1,2}(?: [а-яё]{1,2})*) /gi;

/** "сегодня, 19:56", "вчера, 19:56" or the day and month; not for hydrated markup, the two clocks may differ. */
export function formatDate(isoDate: string, now = new Date()): string {
  const date = new Date(isoDate);
  const dayKey = DAY_KEY_FORMAT.format(date);
  if (dayKey === DAY_KEY_FORMAT.format(now)) {
    return `сегодня, ${TIME_FORMAT.format(date)}`;
  }
  if (dayKey === DAY_KEY_FORMAT.format(new Date(now.getTime() - DAY_MS))) {
    return `вчера, ${TIME_FORMAT.format(date)}`;
  }
  const day = DATE_FORMAT.format(date);
  const year = YEAR_FORMAT.format(date);
  return year === YEAR_FORMAT.format(now) ? day : `${day} ${year}`;
}

export function formatFollowers(count: number): string {
  const category = PLURAL_RULES.select(count);
  const noun = category === "one" ? "подписчик" : category === "few" ? "подписчика" : "подписчиков";
  return `${NUMBER_FORMAT.format(count)} ${noun}`;
}

/** Keeps one and two letter words on the line of the word that follows them. */
export function bindShortWords(text: string): string {
  return text.replace(
    SHORT_WORDS_PATTERN,
    (_match, before: string, words: string) => `${before}${words.split(" ").join(NO_BREAK_SPACE)}${NO_BREAK_SPACE}`,
  );
}

/** The non-empty lines of a text with plain single spaces, for tab titles and descriptions. */
export function plainLines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.replace(/\s+/g, " ").trim())
    .filter(Boolean);
}

/** The first line of a post as its title. */
export function previewTitle(text: string): string {
  const line = text.split("\n").find((candidate) => candidate.trim()) ?? "";
  return bindShortWords(shorten(line, PREVIEW_TITLE_WORDS));
}

/** Splits a text after `limit` words keeping its line breaks; `rest` is empty when the text fits. */
export function splitWords(text: string, limit: number): { head: string; rest: string } {
  const trimmed = text.trim();
  const head = new RegExp(`^(?:\\s*\\S+){0,${limit}}`).exec(trimmed)?.[0] ?? "";
  return { head, rest: trimmed.slice(head.length).trim() };
}

/** A one-line preview of at most `limit` words. */
export function shorten(text: string, limit: number): string {
  const { head, rest } = splitWords(text, limit);
  const line = head.split(/\s+/).join(" ");
  return rest ? `${line}…` : line;
}
