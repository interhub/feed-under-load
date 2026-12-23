"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";

/** Slowly brings the opening photo closer and holds it while it is off the screen. */
export default function PhotoDrift() {
  const pathname = usePathname();

  useEffect(() => {
    const photo = document.querySelector<HTMLElement>("[data-drift]");
    if (!photo || typeof IntersectionObserver !== "function") {
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      const isVisible = entries.some((entry) => entry.isIntersecting);
      photo.dataset.drift = isVisible ? "running" : "paused";
    });
    observer.observe(photo);
    return () => observer.disconnect();
  }, [pathname]);

  return null;
}
