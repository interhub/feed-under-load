"use client";

import { useCallback, useEffect, useState } from "react";

import { parseComments } from "@/lib/parse";
import type { Comment } from "@/lib/types";

const COMMENTS_TIMEOUT_MS = 1200;

type CommentsState =
  | { status: "loading" }
  | { status: "unavailable" }
  | { status: "ok"; items: Comment[] };

export function useComments(postId: number) {
  const [state, setState] = useState<CommentsState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    // AbortController instead of AbortSignal.timeout, which old phones lack
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), COMMENTS_TIMEOUT_MS);
    let isCurrent = true;

    async function load() {
      let items: Comment[] | null = null;
      try {
        const response = await fetch(`/api/posts/${postId}/comments`, {
          signal: controller.signal,
        });
        items = response.ok ? parseComments(await response.json()) : null;
      } catch (error) {
        console.warn("Comments did not load", error);
      }
      clearTimeout(timer);
      if (isCurrent) {
        setState(items ? { status: "ok", items } : { status: "unavailable" });
      }
    }

    void load();
    return () => {
      isCurrent = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, [postId, attempt]);

  const retry = useCallback(() => {
    setState({ status: "loading" });
    setAttempt((value) => value + 1);
  }, []);

  return { state, retry };
}
