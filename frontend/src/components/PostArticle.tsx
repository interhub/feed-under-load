import Link from "next/link";

import { PostMedia } from "@/components/PostMedia";
import { formatDate, splitWords } from "@/lib/format";
import type { Post } from "@/lib/types";

const VISIBLE_WORDS = 60;

export function PostArticle({ post }: { post: Post }) {
  const { head, rest } = splitWords(post.text, VISIBLE_WORDS);
  const [title, ...lines] = head.split(/\r?\n/);
  const body = lines.join("\n").trim();
  return (
    <article className="post">
      <p className="meta">
        <Link href={`/u/${post.author.handle}`} prefetch={false}>
          {post.author.name}
        </Link>
        <time dateTime={post.createdAt}>{formatDate(post.createdAt)}</time>
      </p>
      <h1>{title}</h1>
      {body && <p className="post-text">{body}</p>}
      {rest && (
        <details>
          <summary>Читать дальше</summary>
          <p className="post-text">{rest}</p>
        </details>
      )}
      <PostMedia mediaUrl={post.mediaUrl} />
      <p className="meta">{post.categories.join(", ")}</p>
    </article>
  );
}
