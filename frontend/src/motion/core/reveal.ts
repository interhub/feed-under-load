import { reducedMotion } from "@/motion/core/reducedMotion";
import { readMs, readPx, readString } from "@/motion/core/token";

const MAX_STAGGER_STEPS = 7;

/** The browser calls back outside of any caller, so those steps go through "attempt". */
export function createReveal(attempt: (step: () => void) => void) {
  const animations = new Map<Element, Animation>();
  const reduced = reducedMotion();

  const observer = new IntersectionObserver(
    (entries) =>
      attempt(() => {
        const shown = entries.filter((entry) => entry.isIntersecting).map((entry) => entry.target);
        const stagger = readMs("--motion-stagger");
        const shift = readPx("--motion-shift");
        shown.forEach((element, index) => play(element, Math.min(index, MAX_STAGGER_STEPS) * stagger, shift));
      }),
    { threshold: 0 },
  );

  function forget(element: Element): void {
    observer.unobserve(element);
    animations.delete(element);
  }

  function play(element: Element, delay: number, shift: number): void {
    observer.unobserve(element);
    const animation = animations.get(element);
    if (!animation) return;
    if (animation.effect instanceof KeyframeEffect) {
      animation.effect.setKeyframes([{ offset: 0, opacity: 0, translate: `0px ${shift}px` }]);
    }
    animation.effect?.updateTiming({ delay });
    animation.play();
  }

  // A paused animation hides the element without touching attributes or styles.
  // It changes only opacity: a shifted thin element could leave the visible area and never be noticed.
  function hide(element: Element, timing: KeyframeAnimationOptions): void {
    const animation = element.animate([{ offset: 0, opacity: 0 }], timing);
    animations.set(element, animation);
    animation.pause();
    animation.onfinish = () => forget(element);
    observer.observe(element);
  }

  function finishAll(): void {
    animations.forEach((animation, element) => {
      animation.finish();
      forget(element);
    });
  }

  function cancel(element: Element): void {
    animations.get(element)?.cancel();
    forget(element);
  }

  window.addEventListener("beforeprint", finishAll);
  reduced.addEventListener("change", finishAll);

  return {
    add(elements: Element[]): void {
      if (reduced.matches) return;
      // Anything already on screen or above it is never hidden.
      const below = elements.filter(
        (element) => !animations.has(element) && element.getBoundingClientRect().top >= window.innerHeight,
      );
      if (below.length === 0) return;
      const timing: KeyframeAnimationOptions = {
        duration: readMs("--motion-enter"),
        easing: readString("--motion-ease-out") || "linear",
        fill: "backwards",
      };
      below.forEach((element) => hide(element, timing));
    },
    prune(): void {
      [...animations.keys()].filter((element) => !element.isConnected).forEach(cancel);
    },
    stop(): void {
      window.removeEventListener("beforeprint", finishAll);
      reduced.removeEventListener("change", finishAll);
      [...animations.keys()].forEach(cancel);
      observer.disconnect();
    },
  };
}
