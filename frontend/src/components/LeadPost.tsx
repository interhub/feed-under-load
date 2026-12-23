import Link from "next/link";

import { Byline } from "@/components/Byline";
import { Still } from "@/components/Still";
import { previewTitle } from "@/lib/format";
import { titleClass } from "@/lib/titleClass";
import type { Post } from "@/lib/types";

export function LeadPost({ post }: { post: Post }) {
  const title = previewTitle(post.text);
  return (
    <article className="opening lead">
      <Still url={post.mediaUrl} />
      <div className="over-photo">
        <div className="wrap">
          <Byline post={post} />
          <h2 className={titleClass(title)}>
            <Link href={`/posts/${post.id}`} prefetch={false} className="post-link">
              {title}
            </Link>
          </h2>
        </div>
      </div>
    </article>
  );
}
