const DATE_FORMAT = new Intl.DateTimeFormat("ru-RU", {
  day: "numeric",
  month: "long",
  timeZone: "Europe/Moscow",
});
// "en-US" gives the bare number: "ru-RU" appends "г." to the year
const YEAR_FORMAT = new Intl.DateTimeFormat("en-US", { year: "numeric", timeZone: "Europe/Moscow" });

/** Day and month, with the year when it is not the current one; for server rendering only. */
export function formatDate(isoDate: string, now = new Date()): string {
  const date = new Date(isoDate);
  const day = DATE_FORMAT.format(date);
  const year = YEAR_FORMAT.format(date);
  return year === YEAR_FORMAT.format(now) ? day : `${day} ${year}`;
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
