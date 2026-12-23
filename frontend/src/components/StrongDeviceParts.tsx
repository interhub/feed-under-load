"use client";

import dynamic from "next/dynamic";
import { useSyncExternalStore } from "react";

const PhotoDrift = dynamic(() => import("@/components/PhotoDrift"), { ssr: false });

// The tier is set once before the first paint and never changes
const subscribeToNothing = () => () => {};
const readIsHighTier = () => document.documentElement.dataset.tier === "high";
const serverIsHighTier = () => false;

export function StrongDeviceParts() {
  const isHighTier = useSyncExternalStore(subscribeToNothing, readIsHighTier, serverIsHighTier);
  return isHighTier ? <PhotoDrift /> : null;
}
