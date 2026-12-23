const DATE_FORMAT = new Intl.DateTimeFormat("ru-RU", {
  day: "numeric",
  month: "long",
  timeZone: "Europe/Moscow",
});

export function formatDate(isoDate: string): string {
  return DATE_FORMAT.format(new Date(isoDate));
}

/** Splits a text after `limit` words; `rest` is empty when the text fits. */
export function splitWords(text: string, limit: number): { head: string; rest: string } {
  const words = text.split(/\s+/).filter(Boolean);
  return { head: words.slice(0, limit).join(" "), rest: words.slice(limit).join(" ") };
}

export function shorten(text: string, limit: number): string {
  const { head, rest } = splitWords(text, limit);
  return rest ? `${head}…` : head;
}
