import { expect, test } from "@playwright/test";

import { parsePost, parseProfile } from "@/lib/parse";

// Pure function checks: no page and no running stack are needed
const AUTHOR = { id: 1, handle: "anna", name: "Анна", avatar_url: "/photos/avatar-facade-320.webp" };
const PROFILE = { ...AUTHOR, bio: "", followers_count: 3, is_following: false, cover_url: null };
const POST = { id: 2, text: "t", media_url: "", created_at: "2026-12-23T10:00:00Z", author: AUTHOR, categories: [] };

test("an author carries the avatar address, which may be empty", () => {
  expect(parsePost(POST).author.avatarUrl).toBe("/photos/avatar-facade-320.webp");
  expect(parsePost({ ...POST, author: { ...AUTHOR, avatar_url: "" } }).author.avatarUrl).toBe("");
  for (const value of [undefined, null, 5]) {
    expect(() => parsePost({ ...POST, author: { ...AUTHOR, avatar_url: value } }), String(value)).toThrow(TypeError);
  }
});

test("a profile carries the cover address or null", () => {
  expect(parseProfile(PROFILE).coverUrl).toBeNull();
  expect(parseProfile({ ...PROFILE, cover_url: "/photos/cover-facade-1600.webp" }).coverUrl).toBe(
    "/photos/cover-facade-1600.webp",
  );
  for (const value of [undefined, 5, false]) {
    expect(() => parseProfile({ ...PROFILE, cover_url: value }), String(value)).toThrow(TypeError);
  }
});
