import { parseFeed, parsePost, parseProfile } from "@/lib/parse";
import { SESSION_COOKIE_NAME } from "@/lib/session";
import type { FeedPage, LoadResult, Post, Profile } from "@/lib/types";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";
const BACKEND_TIMEOUT_MS = 1500;
// Keeps the feed page within the 150 visible words
const FEED_PAGE_SIZE = 7;
// The backend has no list of latest posts, so the home page shows these seeded ones
const HOME_POST_IDS = [40, 39, 38];
export const HANDLE_PATTERN = /^[A-Za-z0-9_]{1,32}$/;
const POST_ID_PATTERN = /^[1-9][0-9]{0,17}$/;

type RequestOptions = {
  session?: string;
  body?: unknown;
};

export function requestBackend(path: string, { session, body }: RequestOptions = {}) {
  const headers = new Headers();
  if (session) {
    headers.set("cookie", `${SESSION_COOKIE_NAME}=${encodeURIComponent(session)}`);
  }
  if (body !== undefined) {
    headers.set("content-type", "application/json");
  }
  return fetch(`${BACKEND_URL}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
    signal: AbortSignal.timeout(BACKEND_TIMEOUT_MS),
  });
}

async function load<T>(
  path: string,
  parse: (value: unknown) => T,
  session?: string,
): Promise<LoadResult<T>> {
  try {
    const response = await requestBackend(path, { session });
    if (response.status === 404) {
      return { kind: "not_found" };
    }
    if (response.status === 401) {
      return { kind: "unauthorized" };
    }
    if (!response.ok) {
      console.error(`Backend answered ${response.status} on ${path}`);
      return { kind: "unavailable" };
    }
    return { kind: "ok", data: parse(await response.json()) };
  } catch (error) {
    console.error(`Backend failed on ${path}: ${error instanceof Error ? error.name : "unknown"}`);
    return { kind: "unavailable" };
  }
}

export async function loadPost(id: string): Promise<LoadResult<Post>> {
  if (!POST_ID_PATTERN.test(id)) {
    return { kind: "not_found" };
  }
  return load(`/api/posts/${id}`, parsePost);
}

export async function loadProfile(handle: string, session?: string): Promise<LoadResult<Profile>> {
  if (!HANDLE_PATTERN.test(handle)) {
    return { kind: "not_found" };
  }
  return load(`/api/users/${handle}`, parseProfile, session);
}

export function loadFeed(cursor?: string, session?: string): Promise<LoadResult<FeedPage>> {
  const query = new URLSearchParams({ limit: String(FEED_PAGE_SIZE) });
  if (cursor) {
    query.set("cursor", cursor);
  }
  return load(`/api/feed?${query}`, parseFeed, session);
}

export async function loadHomePosts(): Promise<LoadResult<Post[]>> {
  const results = await Promise.all(HOME_POST_IDS.map((id) => loadPost(String(id))));
  if (results.some((result) => result.kind === "unavailable")) {
    return { kind: "unavailable" };
  }
  return {
    kind: "ok",
    data: results.flatMap((result) => (result.kind === "ok" ? [result.data] : [])),
  };
}
