"use client";

import { useCallback, useState } from "react";

import type { ImageSources } from "@/lib/imageSources";

type FallbackImageProps = ImageSources & {
  sizes: string;
  loading: "lazy" | "eager";
};

/**
 * A decorative picture that hides itself when its file cannot be loaded, so the
 * drawn background of its frame shows instead of the broken picture icon.
 */
export function FallbackImage({ src, srcSet, sizes, width, height, loading }: FallbackImageProps) {
  const [isBroken, setIsBroken] = useState(false);
  // The error event of a file that failed before hydration is not seen by React
  const checkLoadedBeforeHydration = useCallback((image: HTMLImageElement | null) => {
    if (image?.complete && image.currentSrc && image.naturalWidth === 0) {
      setIsBroken(true);
    }
  }, []);

  return (
    // eslint-disable-next-line @next/next/no-img-element -- plain srcset over a drawn fallback, no image optimizer
    <img
      ref={checkLoadedBeforeHydration}
      loading={loading}
      decoding="async"
      sizes={sizes}
      srcSet={srcSet}
      src={src}
      width={width}
      height={height}
      alt=""
      hidden={isBroken}
      onError={() => setIsBroken(true)}
    />
  );
}
