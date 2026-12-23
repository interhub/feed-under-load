type TroubleProps = {
  title: string;
  text: string;
};

export function Trouble({ title, text }: TroubleProps) {
  return (
    <section>
      <h1>{title}</h1>
      <p className="lead">{text}</p>
      {/* A full reload is wanted here, so this is not a client-side link */}
      {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
      <a href="/" className="button">
        На главную
      </a>
    </section>
  );
}
