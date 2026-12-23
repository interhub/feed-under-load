"use client";

import { useCallback, useState } from "react";

import type { ImageSources } from "@/lib/imageSources";

type FallbackImageProps = Omit<ImageSources, "phoneSrcSet"> & {
  sizes?: string;
  isFirst?: boolean;
};

/**
 * A decorative photo that hides itself when its file cannot be loaded, so the plain
 * background of its frame shows instead of the broken picture icon. The first photo of
 * a page is requested at once, the others when the reader comes close to them.
 */
export function FallbackImage({ src, srcSet, sizes, width, height, position, isFirst = false }: FallbackImageProps) {
  const [isBroken, setIsBroken] = useState(false);
  const readStateBeforeHydration = useCallback(
    (image: HTMLImageElement | null) => {
      if (!image) {
        return;
      }
      // The error event of a file that failed before hydration is not seen by React
      if (image.complete && image.currentSrc && image.naturalWidth === 0) {
        setIsBroken(true);
      }
      // Only a photo that is still on its way fades in; one already on the screen never blinks
      if (!image.complete && !isFirst) {
        image.dataset.loading = "";
      }
    },
    [isFirst],
  );

  return (
    // eslint-disable-next-line @next/next/no-img-element -- ready files in several widths, no image optimizer
    <img
      ref={readStateBeforeHydration}
      loading={isFirst ? "eager" : "lazy"}
      fetchPriority={isFirst ? "high" : undefined}
      decoding="async"
      sizes={sizes}
      srcSet={srcSet}
      src={src}
      width={width}
      height={height}
      alt=""
      style={position ? { objectPosition: position } : undefined}
      hidden={isBroken}
      onLoad={(event) => delete event.currentTarget.dataset.loading}
      onError={() => setIsBroken(true)}
    />
  );
}
