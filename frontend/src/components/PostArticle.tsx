import Link from "next/link";
import type { ReactNode } from "react";

import { Byline } from "@/components/Byline";
import { Still } from "@/components/Still";
import { bindShortWords, splitWords } from "@/lib/format";
import { titleClass } from "@/lib/titleClass";
import type { Post } from "@/lib/types";

const VISIBLE_WORDS = 60;

type PostArticleProps = {
  post: Post;
  /** The block beside the text. */
  children: ReactNode;
};

export function PostArticle({ post, children }: PostArticleProps) {
  const { head, rest } = splitWords(post.text, VISIBLE_WORDS);
  const [title = "", ...lines] = head.split(/\r?\n/);
  const body = lines.join("\n").trim();
  return (
    <article className="story">
      <Still url={post.mediaUrl} />
      <div className="story-grid wrap">
        <h1 className={titleClass(title)}>{bindShortWords(title)}</h1>
        <div className="story-body">
          <Byline post={post} hasCategories />
          {body && <p className="story-text">{bindShortWords(body)}</p>}
          {rest && (
            <details>
              <summary>Читать дальше</summary>
              <p className="story-text" data-motion="enter">
                {bindShortWords(rest)}
              </p>
            </details>
          )}
          <Link href={`/u/${post.author.handle}`} prefetch={false} className="button" data-motion="press">
            Страница автора
          </Link>
        </div>
        {children}
      </div>
    </article>
  );
}
