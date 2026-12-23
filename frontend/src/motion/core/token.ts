// Tokens are read at the moment of use, so a changed system setting applies without reload.
export function readString(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

export function readPx(name: string): number {
  return Number.parseFloat(readString(name)) || 0;
}

export function readMs(name: string): number {
  const value = readString(name);
  const amount = Number.parseFloat(value) || 0;
  // CSS minifiers rewrite milliseconds as seconds.
  return value.endsWith("ms") ? amount : amount * 1000;
}
