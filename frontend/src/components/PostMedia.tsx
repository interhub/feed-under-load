import { FallbackImage } from "@/components/FallbackImage";
import { POST_MEDIA_SIZES, postMediaSources } from "@/lib/imageSources";

export function PostMedia({ mediaUrl }: { mediaUrl: string }) {
  const sources = postMediaSources(mediaUrl);
  if (!sources) {
    return null;
  }
  return (
    <span
      className="picture picture-photo blot"
      style={{ aspectRatio: `${sources.width} / ${sources.height}` }}
      aria-hidden="true"
    >
      <FallbackImage {...sources} sizes={POST_MEDIA_SIZES} loading="lazy" />
    </span>
  );
}
