import { type NextRequest, NextResponse } from "next/server";

import { loadFeed, loadLatestPosts, loadPost, loadProfilePage } from "@/lib/backend";
import { encodePageData, PAGE_DATA_HEADER } from "@/lib/pageData";
import { SESSION_COOKIE_NAME } from "@/lib/session";
import type { LoadResult } from "@/lib/types";

// A page cannot set its own status code, so data is loaded here to answer 503 in time
export const config = {
  runtime: "nodejs",
  matcher: ["/", "/posts/:id", "/u/:handle", "/feed"],
};

function loadForUrl(request: NextRequest): Promise<LoadResult<unknown>> {
  const { pathname, searchParams } = request.nextUrl;
  const session = request.cookies.get(SESSION_COOKIE_NAME)?.value;
  const [, section, key = ""] = pathname.split("/");
  if (section === "posts") {
    return loadPost(key);
  }
  const cursor = searchParams.get("cursor") ?? undefined;
  if (section === "u") {
    return loadProfilePage(key, cursor, session);
  }
  if (section === "feed") {
    return loadFeed(cursor, session);
  }
  return loadLatestPosts(cursor);
}

export async function middleware(request: NextRequest) {
  const requestHeaders = new Headers(request.headers);
  requestHeaders.delete(PAGE_DATA_HEADER);

  if (request.method === "GET" || request.method === "HEAD") {
    const result = await loadForUrl(request);
    if (result.kind === "unavailable") {
      const url = request.nextUrl.clone();
      url.pathname = "/unavailable";
      url.search = "";
      return NextResponse.rewrite(url, { status: 503, request: { headers: requestHeaders } });
    }
    requestHeaders.set(PAGE_DATA_HEADER, encodePageData(result));
  }

  return NextResponse.next({ request: { headers: requestHeaders } });
}
