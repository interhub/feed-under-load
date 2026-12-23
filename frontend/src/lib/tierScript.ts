/** Runs before the first paint; any missing signal means a weak device. */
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
