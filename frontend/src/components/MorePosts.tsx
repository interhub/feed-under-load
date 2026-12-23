"use client";

import { type MouseEvent, type ReactNode, useEffect, useRef, useState } from "react";

import { MoreLink } from "@/components/MoreLink";
import { PostItem } from "@/components/PostItem";
import { parseFeed } from "@/lib/parse";
import type { Post } from "@/lib/types";

const MORE_TIMEOUT_MS = 4000;
const APPEAR_STEP_MS = 40;
const APPEAR_MAX_DELAY_MS = 200;
const PLURAL_RULES = new Intl.PluralRules("ru-RU");

type Loaded = { posts: Post[]; cursor: string | null };
type HistoryState = { morePosts?: string } | null;

// The added posts belong to one entry of the browser history: Back brings them to the screen again,
// while a new visit of the same page starts with a fresh list
const loadedLists = new Map<string, Loaded & { storeKey: string }>();

function recall(storeKey: string): Loaded | undefined {
  if (typeof window === "undefined") {
    return undefined;
  }
  const id = (window.history.state as HistoryState)?.morePosts;
  const list = id === undefined ? undefined : loadedLists.get(id);
  return list?.storeKey === storeKey ? list : undefined;
}

function remember(storeKey: string, loaded: Loaded) {
  const state = window.history.state as HistoryState;
  const id = state?.morePosts ?? String(Date.now());
  loadedLists.set(id, { ...loaded, storeKey });
  window.history.replaceState({ ...state, morePosts: id }, "");
}

function describeAdded(count: number): string {
  const category = PLURAL_RULES.select(count);
  if (category === "one") {
    return `Добавлен ${count} пост`;
  }
  return `Добавлено ${count} ${category === "few" ? "поста" : "постов"}`;
}

type MorePostsProps = {
  /** The posts of the first page, rendered on the server. */
  children: ReactNode;
  storeKey: string;
  apiPath: string;
  pageHref: string;
  firstCursor: string;
  firstCount: number;
  hasAuthors: boolean;
};

export function MorePosts({
  children,
  storeKey,
  apiPath,
  pageHref,
  firstCursor,
  firstCount,
  hasAuthors,
}: MorePostsProps) {
  const [loaded, setLoaded] = useState<Loaded>(() => recall(storeKey) ?? { posts: [], cursor: firstCursor });
  // Posts before this place were on the screen already and do not appear again
  const [freshStart, setFreshStart] = useState(() => loaded.posts.length);
  const [status, setStatus] = useState<"idle" | "loading" | "failed">("idle");
  const [announcement, setAnnouncement] = useState("");
  // State is updated too late to stop the second click of a double click
  const isLoadingRef = useRef(false);
  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  // Next.js drops the mark from the history entry when the page is refreshed in place (a Server Action,
  // a link to the same address). New children are the sign of it, so the mark is written again
  useEffect(() => {
    if (loaded.posts.length > 0) {
      remember(storeKey, loaded);
    }
  }, [children, loaded, storeKey]);

  const href = loaded.cursor && `${pageHref}?cursor=${encodeURIComponent(loaded.cursor)}`;

  async function loadMore(cursor: string, fallbackHref: string) {
    isLoadingRef.current = true;
    setStatus("loading");
    setAnnouncement("");
    // AbortController instead of AbortSignal.timeout, which old phones lack
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), MORE_TIMEOUT_MS);
    try {
      const response = await fetch(`${apiPath}&cursor=${encodeURIComponent(cursor)}`, {
        signal: controller.signal,
      });
      // The session is over: the page behind the button offers to sign in
      if (response.status === 401) {
        if (isMountedRef.current) {
          window.location.assign(fallbackHref);
        }
        setStatus("idle");
        return;
      }
      if (!response.ok) {
        throw new Error(`Posts answered ${response.status}`);
      }
      const page = parseFeed(await response.json());
      const next = { posts: [...loaded.posts, ...page.items], cursor: page.nextCursor };
      setFreshStart(loaded.posts.length);
      setLoaded(next);
      setAnnouncement(page.items.length > 0 ? describeAdded(page.items.length) : "");
      setStatus("idle");
    } catch (error) {
      console.warn("Posts did not load", error);
      setStatus("failed");
    } finally {
      clearTimeout(timer);
      isLoadingRef.current = false;
    }
  }

  function handleClick(event: MouseEvent<HTMLAnchorElement>) {
    // A click that asks for a new tab or window stays an ordinary link
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
      return;
    }
    event.preventDefault();
    if (!isLoadingRef.current && loaded.cursor && href) {
      void loadMore(loaded.cursor, href);
    }
  }

  return (
    <>
      <ul className="post-list">
        {children}
        {loaded.posts.map((post, index) => (
          <PostItem
            key={post.id}
            post={post}
            index={firstCount + index}
            hasAuthors={hasAuthors}
            appearDelayMs={
              index < freshStart ? undefined : Math.min((index - freshStart) * APPEAR_STEP_MS, APPEAR_MAX_DELAY_MS)
            }
          />
        ))}
      </ul>
      {href && (
        <MoreLink href={href} isLoading={status === "loading"} hasFailed={status === "failed"} onClick={handleClick} />
      )}
      <p className="visually-hidden" aria-live="polite">
        {announcement}
      </p>
    </>
  );
}
