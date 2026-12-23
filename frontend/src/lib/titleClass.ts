// A longer first line is set smaller, so it stays a heading and not a wall of letters
const LONG_TITLE_CHARS = 70;

export function titleClass(title: string): string {
  return title.length > LONG_TITLE_CHARS ? "title title-long" : "title";
}
