"use client";

import { Illustration } from "@/components/Illustration";
import { useComments } from "@/hooks/useComments";
import { shorten } from "@/lib/format";

const VISIBLE_COMMENTS = 3;
const WORDS_PER_COMMENT = 16;

export function Comments({ postId }: { postId: number }) {
  const { state, retry } = useComments(postId);

  return (
    <section className="comments" aria-live="polite" data-testid="comments">
      <h2>Комментарии</h2>
      {state.status === "loading" && <div className="skeleton" />}
      {state.status === "unavailable" && (
        <div className="comments-later">
          <Illustration name="comments" width={160} height={120} />
          <p className="note">Комментарии загрузим позже.</p>
          <button type="button" className="button button-quiet" onClick={retry}>
            Повторить
          </button>
        </div>
      )}
      {state.status === "ok" && state.items.length === 0 && <p className="note">Пока тихо.</p>}
      {state.status === "ok" && state.items.length > 0 && (
        <ul className="comment-list">
          {state.items.slice(0, VISIBLE_COMMENTS).map((comment) => (
            <li key={comment.id}>
              <strong>{comment.authorName}</strong>
              <p>{shorten(comment.text, WORDS_PER_COMMENT)}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
