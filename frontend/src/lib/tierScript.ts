/**
 * Runs before the first paint. "high" lets in the heavy parts and needs every signal; "low" says only that
 * they stay out. A phone that hides its memory is not weak: short motion works there, see src/motion.
 */
export const TIER_SCRIPT = `(function () {
  var high = false;
  try {
    var n = navigator;
    high =
      n.hardwareConcurrency >= 6 &&
      n.deviceMemory >= 8 &&
      !!n.connection && n.connection.saveData === false &&
      !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  } catch (e) {}
  document.documentElement.setAttribute("data-tier", high ? "high" : "low");
})();`;
