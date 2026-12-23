import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";

import { expect, test } from "@playwright/test";

// Answers every request with the status set by the test; null holds the request open
let answerStatus: number | null = 200;
let server: Server;
// Lets the profile answer while the posts fail
let isProfileHealthy = false;

test.beforeAll(async () => {
  server = createServer((request, response) => {
    if (answerStatus === null) {
      return;
    }
    if (isProfileHealthy && request.url?.startsWith("/api/users/")) {
      response.writeHead(200, { "content-type": "application/json" });
      response.end(JSON.stringify(PROFILE));
      return;
    }
    response.writeHead(answerStatus, { "content-type": "application/json" });
    response.end('{"detail":"stub"}');
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  process.env.BACKEND_URL = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});

test.afterAll(() => {
  server.closeAllConnections();
  server.close();
});

const PROFILE = {
  id: 1,
  handle: "stub",
  name: "Stub",
  bio: "",
  followers_count: 0,
  is_following: false, avatar_url: "", cover_url: null,
};

const CASES: [number, string][] = [
  [400, "not_found"],
  [403, "not_found"],
  [404, "not_found"],
  [422, "not_found"],
  [401, "unauthorized"],
  [500, "unavailable"],
  [502, "unavailable"],
  [503, "unavailable"],
];

test("failed author posts fail the profile page", async () => {
  const { loadProfilePage } = await import("@/lib/backend");
  isProfileHealthy = true;
  try {
    for (const [status, kind] of [[404, "not_found"], [500, "unavailable"]] as const) {
      answerStatus = status;
      expect((await loadProfilePage("stub")).kind, `posts ${status}`).toBe(kind);
    }
  } finally {
    isProfileHealthy = false;
  }
});

test("4xx is a missing page, 5xx, a hung and a refused backend are unavailable", async () => {
  test.setTimeout(20_000);
  const { loadFeed, loadLatestPosts, loadPost } = await import("@/lib/backend");
  for (const [status, kind] of CASES) {
    answerStatus = status;
    expect((await loadFeed("abc", "session")).kind, `feed ${status}`).toBe(kind);
    expect((await loadLatestPosts("abc")).kind, `latest ${status}`).toBe(kind);
    expect((await loadPost("7")).kind, `post ${status}`).toBe(kind);
  }

  answerStatus = null;
  const startedAt = Date.now();
  expect((await loadPost("7")).kind, "hung").toBe("unavailable");
  expect(Date.now() - startedAt).toBeLessThan(2500);

  server.closeAllConnections();
  await new Promise((resolve) => server.close(resolve));
  expect((await loadPost("7")).kind, "refused").toBe("unavailable");
});
