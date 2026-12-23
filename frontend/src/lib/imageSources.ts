export type ImageSources = {
  src: string;
  srcSet?: string;
  width: number;
  height: number;
};

// Post photos are drawn at most 40rem wide inside the 1.25rem page padding
export const POST_MEDIA_SIZES = "(max-width: 42.5rem) calc(100vw - 2.5rem), 40rem";
const POST_MEDIA_WIDTHS = [360, 640, 960] as const;
const POST_MEDIA_DEFAULT_WIDTH = 640;
const POST_MEDIA_FALLBACK_HEIGHT = 480;
// Height to width ratios a post photo may keep: from 1:2 (wide) to 2:1 (tall)
const POST_MEDIA_MIN_RATIO = 0.5;
const POST_MEDIA_MAX_RATIO = 2;

// The small photo beside a post in a list, always drawn 4:3
export const POST_THUMB_SIZES = "(max-width: 40rem) 5.5rem, 7.5rem";
const POST_THUMB_WIDTHS = [120, 240, 360] as const;
const POST_THUMB_WIDTH = 120;
const POST_THUMB_HEIGHT = 90;

// Both side paddings of the page, 1.25rem each
const PAGE_PADDING_PX = 40;

const PICSUM_HOST = "picsum.photos";
const PICSUM_SIZE_PATTERN = /^[1-9][0-9]{0,4}$/;

/**
 * Illustration files are `/illustrations/<name>-<width>.webp` at half, single and
 * double the drawn width, for example `hero-220.webp`, `hero-440.webp`, `hero-880.webp`.
 */
export function illustrationSources(name: string, width: number, height: number): ImageSources {
  const widths = [Math.round(width / 2), width, width * 2];
  return {
    src: `/illustrations/${name}-${width}.webp`,
    srcSet: widths.map((candidate) => `/illustrations/${name}-${candidate}.webp ${candidate}w`).join(", "),
    width,
    height,
  };
}

/** A drawing never grows past its own width and fills the page width below it. */
export function illustrationSizes(width: number): string {
  return `(max-width: ${width + PAGE_PADDING_PX}px) calc(100vw - 2.5rem), ${width}px`;
}

type PicsumAddress = {
  prefix: string[];
  width: number;
  height: number;
  search: string;
};

/** Reads `/seed/<seed>/<w>/<h>`, `/id/<id>/<w>/<h>`, `/<w>/<h>` and `/<size>` addresses. */
function readPicsumAddress(url: URL): PicsumAddress | null {
  if (url.hostname !== PICSUM_HOST || url.username || url.password || url.port) {
    return null;
  }
  const segments = url.pathname.split("/").filter(Boolean);
  const hasPrefix = segments[0] === "seed" || segments[0] === "id";
  const prefix = hasPrefix ? segments.slice(0, 2) : [];
  const sizes = segments.slice(prefix.length);
  if ((hasPrefix && prefix.length !== 2) || sizes.length < 1 || sizes.length > 2) {
    return null;
  }
  if (!sizes.every((size) => PICSUM_SIZE_PATTERN.test(size))) {
    return null;
  }
  const width = Number(sizes[0]);
  const height = Number(sizes[1] ?? sizes[0]);
  return { prefix, width, height, search: url.search };
}

function picsumSources(
  { prefix, search }: PicsumAddress,
  widths: readonly number[],
  defaultWidth: number,
  ratio: number,
): ImageSources {
  const heightFor = (width: number) => Math.round(width * ratio);
  // The URL parser already left the path segments percent-encoded
  const path = prefix.map((segment) => `${segment}/`).join("");
  const address = (width: number) => `https://${PICSUM_HOST}/${path}${width}/${heightFor(width)}${search}`;
  return {
    src: address(defaultWidth),
    srcSet: widths.map((width) => `${address(width)} ${width}w`).join(", "),
    width: defaultWidth,
    height: heightFor(defaultWidth),
  };
}

function readHttpUrl(value: string): URL | null {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url : null;
  } catch {
    return null;
  }
}

/**
 * Picsum photos get one address per width, keeping the aspect ratio of the stored
 * address when it lies between 1:2 and 2:1 and using 4:3 otherwise. Any other
 * http(s) address is shown as it is; anything else is not shown.
 */
export function postMediaSources(mediaUrl: string): ImageSources | null {
  const url = readHttpUrl(mediaUrl.trim());
  if (!url) {
    return null;
  }
  const picsum = readPicsumAddress(url);
  if (!picsum) {
    return {
      src: url.href,
      width: POST_MEDIA_DEFAULT_WIDTH,
      height: POST_MEDIA_FALLBACK_HEIGHT,
    };
  }
  // An extreme stored ratio would stretch or flatten the frame, so it becomes 4:3
  const storedRatio = picsum.height / picsum.width;
  const ratio =
    storedRatio >= POST_MEDIA_MIN_RATIO && storedRatio <= POST_MEDIA_MAX_RATIO
      ? storedRatio
      : POST_MEDIA_FALLBACK_HEIGHT / POST_MEDIA_DEFAULT_WIDTH;
  return picsumSources(picsum, POST_MEDIA_WIDTHS, POST_MEDIA_DEFAULT_WIDTH, ratio);
}

/** The same photo for a list: small picsum files cut to 4:3, any other http(s) address as it is. */
export function postThumbSources(mediaUrl: string): ImageSources | null {
  const url = readHttpUrl(mediaUrl.trim());
  if (!url) {
    return null;
  }
  const picsum = readPicsumAddress(url);
  if (!picsum) {
    return { src: url.href, width: POST_THUMB_WIDTH, height: POST_THUMB_HEIGHT };
  }
  return picsumSources(picsum, POST_THUMB_WIDTHS, POST_THUMB_WIDTH, POST_THUMB_HEIGHT / POST_THUMB_WIDTH);
}
