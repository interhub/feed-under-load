import Link from "next/link";

import { Avatar } from "@/components/Avatar";
import { formatDate } from "@/lib/format";
import type { Post } from "@/lib/types";

type BylineProps = {
  post: Post;
  hasCategories?: boolean;
};

export function Byline({ post, hasCategories = false }: BylineProps) {
  const { author, categories, createdAt } = post;
  return (
    <div className="byline">
      <Avatar name={author.name} url={author.avatarUrl} />
      <div>
        <Link href={`/u/${author.handle}`} prefetch={false} className="byline-name">
          {author.name}
        </Link>
        <p className="byline-date">
          <time dateTime={createdAt}>{formatDate(createdAt)}</time>
          {hasCategories && categories.length > 0 && <span className="byline-category">{categories.join(", ")}</span>}
        </p>
      </div>
    </div>
  );
}
