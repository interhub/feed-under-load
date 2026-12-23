import type { ReactNode } from "react";

import { Still } from "@/components/Still";
import { bindShortWords } from "@/lib/format";
import { titleClass } from "@/lib/titleClass";

type SceneProps = {
  title: string;
  text: string;
  photoUrl: string;
  /** The way out of the page. */
  children: ReactNode;
};

/** A page with nothing to list: one photo on the whole screen, a line of text and the way out. */
export function Scene({ title, text, photoUrl, children }: SceneProps) {
  return (
    <section className="opening scene">
      <Still url={photoUrl} />
      <div className="over-photo">
        <div className="wrap">
          <h1 className={titleClass(title)}>{title}</h1>
          <p className="scene-text">{bindShortWords(text)}</p>
          {children}
        </div>
      </div>
    </section>
  );
}
