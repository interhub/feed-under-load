type IllustrationProps = {
  name: "hero" | "post" | "author" | "empty-feed" | "comments";
  width: number;
  height: number;
};

/**
 * `object` shows its child when the file cannot be loaded, without scripts
 * and without the broken picture icon that `img` leaves.
 */
export function Illustration({ name, width, height }: IllustrationProps) {
  return (
    <object
      className="illustration"
      data={`/illustrations/${name}.webp`}
      type="image/webp"
      width={width}
      height={height}
      style={{ maxWidth: width, aspectRatio: `${width} / ${height}` }}
      aria-hidden="true"
      tabIndex={-1}
    >
      <span className="blot" />
    </object>
  );
}
