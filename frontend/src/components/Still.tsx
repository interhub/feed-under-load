import { Photo } from "@/components/Photo";

// The photo is wider than the screen when a tall frame cuts its sides
const STILL_SIZES = "max(100vw, 132vh)";

/** The photo from edge to edge that opens a page. */
export function Still({ url }: { url: string }) {
  return (
    <div className="still" data-drift="">
      <Photo url={url} sizes={STILL_SIZES} isWideOnPhone isFirst />
    </div>
  );
}
