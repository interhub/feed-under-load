import { PHOTO_FOCUS } from "@/lib/photoFocus";

export type ImageSources = {
  src: string;
  srcSet?: string;
  phoneSrcSet?: string;
  width: number;
  height: number;
  position?: string;
};

// Own photos are `/photos/<name>-<width>.webp`; every listed width up to the stored one exists
const PHOTO_WIDTHS = [160, 320, 640, 960, 1600] as const;
const OWN_PHOTO_PATTERN = new RegExp(`^/photos/([a-z0-9-]+)-(${PHOTO_WIDTHS.join("|")})\\.webp$`);
const PHOTO_DEFAULT_WIDTH = 640;
// A phone gets a lighter file than its pixel density asks for, up to this width
const PHONE_MAX_WIDTH = 960;
// Height to width ratio of every own photo
const PHOTO_RATIO = 2 / 3;
const EXTERNAL_PHOTO_WIDTH = 1200;
const EXTERNAL_PHOTO_HEIGHT = 800;
const AVATAR_WIDTH = 160;
const AVATAR_DOUBLE_WIDTH = 320;

type OwnPhoto = { name: string; width: number };

function readOwnPhoto(value: string): OwnPhoto | null {
  const [, name, width] = OWN_PHOTO_PATTERN.exec(value) ?? [];
  return name && width ? { name, width: Number(width) } : null;
}

function photoFile(name: string, width: number): string {
  return `/photos/${name}-${width}.webp`;
}

function readHttpUrl(value: string): URL | null {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url : null;
  } catch {
    return null;
  }
}

/** An own photo gets one file per width; any other http(s) address is shown as it is. */
export function photoSources(url: string): ImageSources | null {
  const address = url.trim();
  const photo = readOwnPhoto(address);
  if (!photo) {
    const external = readHttpUrl(address);
    return external && { src: external.href, width: EXTERNAL_PHOTO_WIDTH, height: EXTERNAL_PHOTO_HEIGHT };
  }
  const { name, width } = photo;
  const sources: ImageSources = {
    src: photoFile(name, Math.min(width, PHOTO_DEFAULT_WIDTH)),
    srcSet: PHOTO_WIDTHS.filter((candidate) => candidate <= width)
      .map((candidate) => `${photoFile(name, candidate)} ${candidate}w`)
      .join(", "),
    width,
    height: Math.round(width * PHOTO_RATIO),
  };
  if (width >= PHONE_MAX_WIDTH) {
    sources.phoneSrcSet = `${photoFile(name, PHOTO_DEFAULT_WIDTH)} 1x, ${photoFile(name, PHONE_MAX_WIDTH)} 1.5x`;
  }
  // A name such as "constructor" must not read an inherited property
  if (Object.prototype.hasOwnProperty.call(PHOTO_FOCUS, name)) {
    sources.position = PHOTO_FOCUS[name];
  }
  return sources;
}

/** A square author photo; an own one has a second file for dense screens when it is wide enough. */
export function avatarSources(url: string): ImageSources | null {
  const address = url.trim();
  const size = { width: AVATAR_WIDTH, height: AVATAR_WIDTH };
  const photo = readOwnPhoto(address);
  if (!photo) {
    const external = readHttpUrl(address);
    return external && { src: external.href, ...size };
  }
  const src = photoFile(photo.name, AVATAR_WIDTH);
  if (photo.width < AVATAR_DOUBLE_WIDTH) {
    return { src, ...size };
  }
  return { src, srcSet: `${src} 1x, ${photoFile(photo.name, AVATAR_DOUBLE_WIDTH)} 2x`, ...size };
}
