import { FallbackImage } from "@/components/FallbackImage";
import { illustrationSizes, illustrationSources } from "@/lib/imageSources";

type IllustrationProps = {
  name: "hero" | "author" | "empty-feed" | "comments";
  width: number;
  height: number;
  loading?: "lazy" | "eager";
};

export function Illustration({ name, width, height, loading = "lazy" }: IllustrationProps) {
  return (
    <span
      className="picture blot"
      style={{ maxWidth: width, aspectRatio: `${width} / ${height}` }}
      aria-hidden="true"
    >
      <FallbackImage
        {...illustrationSources(name, width, height)}
        sizes={illustrationSizes(width)}
        loading={loading}
      />
    </span>
  );
}
