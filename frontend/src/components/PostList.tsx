import Link from "next/link";

import { formatDate, shorten } from "@/lib/format";
import type { Post } from "@/lib/types";

type PostListProps = {
  posts: Post[];
  wordsPerPost: number;
};

export function PostList({ posts, wordsPerPost }: PostListProps) {
  return (
    <ul className="post-list">
      {posts.map((post) => (
        <li key={post.id}>
          <article>
            <p className="meta">
              <Link href={`/u/${post.author.handle}`} prefetch={false}>
                {post.author.name}
              </Link>
              <time dateTime={post.createdAt}>{formatDate(post.createdAt)}</time>
            </p>
            <Link href={`/posts/${post.id}`} prefetch={false} className="post-link">
              {shorten(post.text, wordsPerPost)}
            </Link>
          </article>
        </li>
      ))}
    </ul>
  );
}
