/** Web Animations ignore the CSS rule for reduced motion, so scripts ask for the setting themselves. */
export function reducedMotion(): MediaQueryList {
  return window.matchMedia("(prefers-reduced-motion: reduce)");
}
