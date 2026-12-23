import { existsSync } from "node:fs";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

import { avatarSources, photoSources } from "@/lib/imageSources";
import { PHOTO_FOCUS } from "@/lib/photoFocus";

// Pure function checks: no page and no running stack are needed
const file = (name: string, width: number) => `/photos/${name}-${width}.webp`;
const srcSet = (name: string, widths: number[]) => widths.map((width) => `${file(name, width)} ${width}w`).join(", ");

const REJECTED = [
  "",
  "   ",
  "not an address",
  "javascript:alert(1)",
  "data:image/png;base64,AAAA",
  "ftp://example.com/x.webp",
  "/photos/../x-640.webp",
  "/photos/A-640.webp",
  "/photos/x-700.webp",
  "/photos/x-640.webp?a=1",
  "//host/x.webp",
];

test("an own photo lists every width up to the stored one", () => {
  const phoneSrcSet = "/photos/rain-street-640.webp 1x, /photos/rain-street-960.webp 1.5x";
  const rows = [
    { stored: 1600, widths: [160, 320, 640, 960, 1600], src: 640, height: 1067, phoneSrcSet },
    { stored: 960, widths: [160, 320, 640, 960], src: 640, height: 640, phoneSrcSet },
    { stored: 640, widths: [160, 320, 640], src: 640, height: 427 },
    { stored: 320, widths: [160, 320], src: 320, height: 213 },
    { stored: 160, widths: [160], src: 160, height: 107 },
  ];
  for (const { stored, widths, src, height, ...phone } of rows) {
    const expected = {
      src: file("rain-street", src),
      srcSet: srcSet("rain-street", widths),
      width: stored,
      height,
      position: "78% 62%",
      ...phone,
    };
    expect(photoSources(file("rain-street", stored)), String(stored)).toStrictEqual(expected);
    expect(photoSources(file("rain-street", stored)), "repeated call").toStrictEqual(expected);
  }
});

test("a photo without a focus point has no position", () => {
  for (const name of ["x-1", "constructor"]) {
    expect(photoSources(file(name, 320)), name).toStrictEqual({
      src: file(name, 320),
      srcSet: srcSet(name, [160, 320]),
      width: 320,
      height: 213,
    });
  }
});

test("another http address is shown as it is and anything else is not shown", () => {
  for (const href of ["https://example.com/photo.jpg", "http://example.com/photos/x-640.webp"]) {
    expect(photoSources(href), href).toStrictEqual({ src: href, width: 1200, height: 800 });
  }
  for (const value of REJECTED) {
    expect(photoSources(value), value).toBeNull();
  }
});

test("an avatar is a 160 square with a double file when one is stored", () => {
  const src = "/photos/avatar-facade-160.webp";
  expect(avatarSources("/photos/avatar-facade-320.webp")).toStrictEqual({
    src,
    srcSet: `${src} 1x, /photos/avatar-facade-320.webp 2x`,
    width: 160,
    height: 160,
  });
  expect(avatarSources(src)).toStrictEqual({ src, width: 160, height: 160 });
  const href = "https://example.com/a.jpg";
  expect(avatarSources(href)).toStrictEqual({ src: href, width: 160, height: 160 });
  for (const value of REJECTED) {
    expect(avatarSources(value), value).toBeNull();
  }
});

test("every focus point belongs to a stored photo", () => {
  expect(Object.keys(PHOTO_FOCUS)).toHaveLength(46);
  expect(PHOTO_FOCUS["rain-street"]).toBe("78% 62%");
  for (const [name, position] of Object.entries(PHOTO_FOCUS)) {
    expect(position, name).toMatch(/^\d{1,3}% \d{1,3}%$/);
    expect(existsSync(join(__dirname, "../public", file(name, 640))), name).toBe(true);
  }
});
