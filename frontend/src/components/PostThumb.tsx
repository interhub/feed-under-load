import Link from "next/link";

import { FallbackImage } from "@/components/FallbackImage";
import { POST_THUMB_SIZES, postThumbSources } from "@/lib/imageSources";

type PostThumbProps = {
  postId: number;
  mediaUrl: string;
};

/** Opens the post like its text does, so the keyboard and screen readers meet only the text link. */
export function PostThumb({ postId, mediaUrl }: PostThumbProps) {
  const sources = postThumbSources(mediaUrl);
  if (!sources) {
    return null;
  }
  return (
    <Link
      href={`/posts/${postId}`}
      prefetch={false}
      className="post-thumb picture picture-photo blot"
      tabIndex={-1}
      aria-hidden="true"
    >
      <FallbackImage {...sources} sizes={POST_THUMB_SIZES} loading="lazy" />
    </Link>
  );
}
