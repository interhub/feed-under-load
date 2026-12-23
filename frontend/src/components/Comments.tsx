"use client";

import { Avatar } from "@/components/Avatar";
import { useComments } from "@/hooks/useComments";

const VISIBLE_COMMENTS = 3;
const SKELETON_ROWS = Array.from({ length: VISIBLE_COMMENTS }, (_, index) => index);

export function Comments({ postId }: { postId: number }) {
  const { state, retry } = useComments(postId);

  return (
    <section className="comments" aria-live="polite" data-testid="comments">
      <h2>Комментарии</h2>
      {state.status === "loading" && (
        <div className="skeleton" aria-hidden="true">
          {SKELETON_ROWS.map((row) => (
            <span key={row} />
          ))}
        </div>
      )}
      {state.status === "unavailable" && (
        <div className="comments-later">
          <p>Комментарии загрузим позже.</p>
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
              <Avatar name={comment.authorName} />
              <div>
                <strong>{comment.authorName}</strong>
                <p>{comment.text}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
