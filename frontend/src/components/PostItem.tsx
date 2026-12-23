import Link from "next/link";

import { Byline } from "@/components/Byline";
import { Photo } from "@/components/Photo";
import { formatDate, previewTitle } from "@/lib/format";
import type { Post } from "@/lib/types";

// On a wide screen the first two posts stand side by side and a frame of 41.7% or 58.3%
// of the page shows a photo about as wide as 60% of it; the page stops growing at 96rem
const FIRST_SIZES = "(min-width: 102rem) 966px, (min-width: 56rem) 60vw, 100vw";
const SECOND_SIZES = "(min-width: 102rem) 966px, (min-width: 56rem) 60vw, (min-width: 40rem) 15rem, 11rem";
const SMALL_SIZES = "(min-width: 56rem) 13rem, (min-width: 40rem) 15rem, 11rem";
const LARGE_POST_SIZES = [FIRST_SIZES, SECOND_SIZES];

type PostItemProps = {
  post: Post;
  /** Place of the post in its list. */
  index: number;
  isFirstOnPage?: boolean;
  hasAuthors: boolean;
  /** Set for a post that has just been added under the ones on the screen. */
  appearDelayMs?: number;
};

export function PostItem({ post, index, isFirstOnPage = false, hasAuthors, appearDelayMs }: PostItemProps) {
  const isAdded = appearDelayMs !== undefined;
  return (
    <li
      className={isAdded ? "post-added" : undefined}
      style={isAdded ? { animationDelay: `${appearDelayMs}ms` } : undefined}
    >
      <article className="post">
        <div className="post-photo">
          <Photo
            url={post.mediaUrl}
            sizes={LARGE_POST_SIZES[index] ?? SMALL_SIZES}
            isWideOnPhone={index === 0}
            isFirst={isFirstOnPage && index === 0}
          />
        </div>
        <div className="post-text">
          {hasAuthors ? (
            <Byline post={post} />
          ) : (
            <time className="post-date" dateTime={post.createdAt}>
              {formatDate(post.createdAt)}
            </time>
          )}
          <h2 className="post-title">
            <Link href={`/posts/${post.id}`} prefetch={false} className="post-link">
              {previewTitle(post.text)}
            </Link>
          </h2>
        </div>
      </article>
    </li>
  );
}
