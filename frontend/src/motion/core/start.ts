import { playPop } from "@/motion/core/pop";
import { createReveal } from "@/motion/core/reveal";
import { isWeakPhone } from "@/motion/core/weakPhone";

const REVEAL = '[data-motion~="reveal"]';

function findRevealed(root: Element): Element[] {
  const inner = [...root.querySelectorAll(REVEAL)];
  return root.matches(REVEAL) ? [root, ...inner] : inner;
}

function canAnimate(): boolean {
  return typeof IntersectionObserver === "function" && typeof Element.prototype.animate === "function";
}

/** After any failure the page stands still: nothing stays hidden and React never sees the exception. */
function watchPage(): () => void {
  const stoppers: (() => void)[] = [];
  const stop = () => stoppers.splice(0).forEach((stopPart) => stopPart());
  const attempt = (step: () => void) => {
    try {
      step();
    } catch (error) {
      stop();
      console.error("Motion is off:", error);
    }
  };

  attempt(() => {
    const reveal = createReveal(attempt);
    stoppers.push(reveal.stop);
    // All new nodes at once: one by one, the browser recalculates the page after every hidden block.
    const discover = (roots: Element[]) => reveal.add([...new Set(roots.flatMap(findRevealed))]);

    const observer = new MutationObserver((records) =>
      attempt(() => {
        reveal.prune();
        const added = [...new Set(records.flatMap((record) => [...record.addedNodes]))].filter(
          (node): node is Element => node instanceof Element && node.isConnected,
        );
        playPop(added);
        discover(added);
      }),
    );
    stoppers.push(() => observer.disconnect());
    observer.observe(document.documentElement, { childList: true, subtree: true });
    discover([document.documentElement]);
  });

  return stop;
}

/** Starts the motion of the page and returns the function that stops it. */
export function startMotion(): () => void {
  const root = document.documentElement;
  if (isWeakPhone()) root.setAttribute("data-motion-level", "low");

  // iOS Safari applies :active only when the page listens to touches.
  const touch = () => undefined;
  document.addEventListener("touchstart", touch, { passive: true });

  const stopWatching = canAnimate() ? watchPage() : () => undefined;
  return () => {
    stopWatching();
    document.removeEventListener("touchstart", touch);
    root.removeAttribute("data-motion-level");
  };
}
