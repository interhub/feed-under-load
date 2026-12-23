import Link from "next/link";

import { Illustration } from "@/components/Illustration";
import { formatDate, splitWords } from "@/lib/format";
import type { Post } from "@/lib/types";

const VISIBLE_WORDS = 60;

export function PostArticle({ post }: { post: Post }) {
  const { head, rest } = splitWords(post.text, VISIBLE_WORDS);
  return (
    <article className="post">
      <p className="meta">
        <Link href={`/u/${post.author.handle}`} prefetch={false}>
          {post.author.name}
        </Link>
        <time dateTime={post.createdAt}>{formatDate(post.createdAt)}</time>
      </p>
      <h1>{head}</h1>
      {rest && (
        <details>
          <summary>Читать дальше</summary>
          <p>{rest}</p>
        </details>
      )}
      <Illustration name="post" width={640} height={480} />
      <p className="meta">{post.categories.join(", ")}</p>
    </article>
  );
}
