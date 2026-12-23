import { parseFeed, parsePost, parseProfile } from "@/lib/parse";
import { SESSION_COOKIE_NAME } from "@/lib/session";
import type { FeedPage, LoadResult, Post, Profile, ProfilePageData } from "@/lib/types";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";
const BACKEND_TIMEOUT_MS = 1500;
// Two large posts and then pairs, so a list has no empty corner; the home page opens
// with one more post. All three keep a page within 150 visible words
const FEED_PAGE_SIZE = 6;
export const HOME_PAGE_SIZE = 5;
// Added under the home list, which already has its opening post
export const HOME_MORE_SIZE = 6;
export const AUTHOR_PAGE_SIZE = 6;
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
    if (response.status === 401) {
      return { kind: "unauthorized" };
    }
    // A rejected address (unknown id, bad cursor) is a missing page, not a broken server
    if (response.status >= 400 && response.status < 500) {
      if (response.status !== 404) {
        console.warn(`Backend rejected ${path} with ${response.status}`);
      }
      return { kind: "not_found" };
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

function pageQuery(limit: number, cursor?: string): URLSearchParams {
  const query = new URLSearchParams({ limit: String(limit) });
  if (cursor) {
    query.set("cursor", cursor);
  }
  return query;
}

export function feedPath(cursor?: string): string {
  return `/api/feed?${pageQuery(FEED_PAGE_SIZE, cursor)}`;
}

export function latestPostsPath(limit: number, cursor?: string): string {
  return `/api/posts?${pageQuery(limit, cursor)}`;
}

export function authorPostsPath(handle: string, cursor?: string): string {
  const query = pageQuery(AUTHOR_PAGE_SIZE, cursor);
  query.set("author", handle);
  return `/api/posts?${query}`;
}

export function loadFeed(cursor?: string, session?: string): Promise<LoadResult<FeedPage>> {
  return load(feedPath(cursor), parseFeed, session);
}

/** The latest posts of all authors, public for guests and signed-in users alike. */
export function loadLatestPosts(cursor?: string): Promise<LoadResult<FeedPage>> {
  return load(latestPostsPath(HOME_PAGE_SIZE, cursor), parseFeed);
}

/** The profile and one page of the author's posts; either failure fails the whole page. */
export async function loadProfilePage(
  handle: string,
  cursor?: string,
  session?: string,
): Promise<LoadResult<ProfilePageData>> {
  if (!HANDLE_PATTERN.test(handle)) {
    return { kind: "not_found" };
  }
  // Public like the home list, so no session is sent for the posts
  const [profile, posts] = await Promise.all([
    loadProfile(handle, session),
    load(authorPostsPath(handle, cursor), parseFeed),
  ]);
  if (profile.kind !== "ok") {
    return profile;
  }
  if (posts.kind !== "ok") {
    return posts;
  }
  return { kind: "ok", data: { profile: profile.data, posts: posts.data } };
}
