import { MoreLink } from "@/components/MoreLink";
import { PostList } from "@/components/PostList";
import type { FeedPage } from "@/lib/types";

// Words left for post texts under the profile card, shared between the posts
const AUTHOR_WORD_BUDGET = 60;

type AuthorPostsProps = {
  handle: string;
  posts: FeedPage;
};

export function AuthorPosts({ handle, posts }: AuthorPostsProps) {
  const { items, nextCursor } = posts;
  const wordsPerPost = Math.max(3, Math.floor(AUTHOR_WORD_BUDGET / Math.max(1, items.length)));

  return (
    <section>
      <h2>Посты</h2>
      {items.length > 0 ? (
        <PostList posts={items} wordsPerPost={wordsPerPost} />
      ) : (
        <p className="note">Пока ни одного поста.</p>
      )}
      {nextCursor && <MoreLink href={`/u/${handle}?cursor=${encodeURIComponent(nextCursor)}`} />}
    </section>
  );
}
