import { reducedMotion } from "@/motion/core/reducedMotion";
import { readMs, readString } from "@/motion/core/token";

const POP = '[data-motion~="pop"]';

/** Only an element added by itself answers an action; one that came inside a new page stands still. */
export function playPop(added: Element[]): void {
  const popped = added.filter((element) => element.matches(POP));
  if (popped.length === 0 || reducedMotion().matches) return;
  popped.forEach((element) =>
    element.animate([{ offset: 0, opacity: 0, scale: readString("--motion-pop-scale") }], {
      duration: readMs("--motion-enter"),
      easing: readString("--motion-spring") || "linear",
      fill: "backwards",
    }),
  );
}
