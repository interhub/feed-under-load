import { expect, test } from "@playwright/test";
import { postMediaSources, postThumbSources } from "@/lib/imageSources";

// Pure function checks: no page and no running stack are needed
const PICSUM = "https://picsum.photos";

const picsumSources = (base: string, search = "") => ({
  src: `${base}/640/480${search}`,
  srcSet: `${base}/360/270${search} 360w, ${base}/640/480${search} 640w, ${base}/960/720${search} 960w`,
  width: 640,
  height: 480,
});

const shownAsIs = (href: string) => ({ src: href, width: 640, height: 480 });

test("a very tall picsum address gets a 4:3 frame", () => {
  expect(postMediaSources(`${PICSUM}/1/99999`)).toEqual(picsumSources(PICSUM));
});

test("a very wide picsum address gets a 4:3 frame without zero heights", () => {
  expect(postMediaSources(`${PICSUM}/99999/1`)).toEqual(picsumSources(PICSUM));
});

test("picsum ratios at the 1:2 and 2:1 bounds are kept", () => {
  expect(postMediaSources(`${PICSUM}/800/400`)).toMatchObject({ src: `${PICSUM}/640/320`, height: 320 });
  expect(postMediaSources(`${PICSUM}/400/800`)).toMatchObject({ src: `${PICSUM}/640/1280`, height: 1280 });
});

test("picsum ratios just past the bounds become 4:3", () => {
  expect(postMediaSources(`${PICSUM}/801/400`)).toEqual(picsumSources(PICSUM));
  expect(postMediaSources(`${PICSUM}/400/801`)).toEqual(picsumSources(PICSUM));
});

test("every picsum frame has positive sides and a bounded ratio", () => {
  const sides = [1, 2, 3, 7, 99, 640, 99999];
  for (const width of sides) {
    for (const height of sides) {
      const sources = postMediaSources(`${PICSUM}/${width}/${height}`);
      const label = `${width}/${height}`;
      expect(sources, label).not.toBeNull();
      expect(sources?.width, label).toBe(640);
      expect(sources?.height, label).toBeGreaterThanOrEqual(320);
      expect(sources?.height, label).toBeLessThanOrEqual(1280);
      expect(sources?.srcSet, label).not.toMatch(/\/0(\/|\?| |$)/);
    }
  }
});

test("a normal picsum address keeps 640x480 and three widths", () => {
  expect(postMediaSources(`${PICSUM}/800/600`)).toEqual(picsumSources(PICSUM));
});

test("a seeded picsum address keeps its seed and query", () => {
  expect(postMediaSources(`${PICSUM}/seed/x/800/600`)).toEqual(picsumSources(`${PICSUM}/seed/x`));
  expect(postMediaSources(`${PICSUM}/seed/a/800/600?grayscale`)).toEqual(
    picsumSources(`${PICSUM}/seed/a`, "?grayscale"),
  );
});

test("zero, non-numeric and huge picsum sizes are shown as they are", () => {
  for (const path of ["/0/0", "/abc/def", "/800/abc", "/1e9/1", "/1/1e9", "/100000/1", "/-1/600"]) {
    const href = `${PICSUM}${path}`;
    expect(postMediaSources(href), path).toEqual(shownAsIs(href));
  }
});

test("other http addresses are shown as they are and other schemes are not shown", () => {
  expect(postMediaSources("https://example.com/photo.jpg")).toEqual(shownAsIs("https://example.com/photo.jpg"));
  expect(postMediaSources("javascript:alert(1)")).toBeNull();
});

test("a list photo asks picsum for small 4:3 files whatever the stored size", () => {
  const base = `${PICSUM}/seed/x`;
  for (const size of ["800/600", "400/801"]) {
    expect(postThumbSources(`${base}/${size}`), size).toEqual({
      src: `${base}/120/90`,
      srcSet: `${base}/120/90 120w, ${base}/240/180 240w, ${base}/360/270 360w`,
      width: 120,
      height: 90,
    });
  }
  expect(postThumbSources("https://example.com/photo.jpg")).toEqual({
    src: "https://example.com/photo.jpg",
    width: 120,
    height: 90,
  });
  expect(postThumbSources("javascript:alert(1)")).toBeNull();
});
