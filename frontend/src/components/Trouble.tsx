import { Scene } from "@/components/Scene";

type TroubleProps = {
  title: string;
  text: string;
  photoUrl: string;
};

export function Trouble(props: TroubleProps) {
  return (
    <Scene {...props}>
      {/* A full reload is wanted here, so this is not a client-side link */}
      {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
      <a href="/" className="button" data-motion="press">
        На главную
      </a>
    </Scene>
  );
}
