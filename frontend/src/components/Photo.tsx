import { FallbackImage } from "@/components/FallbackImage";
import { photoSources } from "@/lib/imageSources";

type PhotoProps = {
  url: string;
  sizes: string;
  /** The photo fills the width of a phone: its largest file is not offered there. */
  isWideOnPhone?: boolean;
  isFirst?: boolean;
};

/** Fills the frame around it; `sizes` counts the part of the photo cut off by the frame. */
export function Photo({ url, sizes, isWideOnPhone = false, isFirst = false }: PhotoProps) {
  const sources = photoSources(url);
  if (!sources) {
    return null;
  }
  const { phoneSrcSet, ...image } = sources;
  return (
    <picture>
      {isWideOnPhone && phoneSrcSet && <source media="(max-width: 40rem)" srcSet={phoneSrcSet} />}
      <FallbackImage {...image} sizes={image.srcSet ? sizes : undefined} isFirst={isFirst} />
    </picture>
  );
}
