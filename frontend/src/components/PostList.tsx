import { MorePosts } from "@/components/MorePosts";
import { PostItem } from "@/components/PostItem";
import type { Post } from "@/lib/types";

type NextPage = {
  cursor: string | null;
  /** The public API address of this list, without the cursor. */
  apiPath: string;
  /** The page that opens the next posts when the button is used as a link. */
  pageHref: string;
};

type PostListProps = {
  posts: Post[];
  /** The list opens the page, so its first photo is requested at once. */
  isFirstOnPage?: boolean;
  /** One author's page names the author once, above the list. */
  hasAuthors?: boolean;
  nextPage?: NextPage;
};

export function PostList({ posts, isFirstOnPage = false, hasAuthors = true, nextPage }: PostListProps) {
  const items = posts.map((post, index) => (
    <PostItem key={post.id} post={post} index={index} isFirstOnPage={isFirstOnPage} hasAuthors={hasAuthors} />
  ));
  if (!nextPage?.cursor) {
    return <ul className="post-list">{items}</ul>;
  }
  const { cursor, apiPath, pageHref } = nextPage;
  // Two lists may show the same posts, so the address is a part of the key
  const storeKey = [apiPath, ...posts.map((post) => post.id), cursor].join(" ");
  return (
    <MorePosts
      key={storeKey}
      storeKey={storeKey}
      apiPath={apiPath}
      pageHref={pageHref}
      firstCursor={cursor}
      firstCount={posts.length}
      hasAuthors={hasAuthors}
    >
      {items}
    </MorePosts>
  );
}
