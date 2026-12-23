import { FallbackImage } from "@/components/FallbackImage";
import { avatarSources } from "@/lib/imageSources";

type AvatarProps = {
  name: string;
  url?: string;
};

/** The first letter of the name stays under the photo and shows when there is none. */
export function Avatar({ name, url = "" }: AvatarProps) {
  const sources = avatarSources(url);
  return (
    <span className="avatar" aria-hidden="true">
      {name.trim().slice(0, 1).toUpperCase()}
      {sources && <FallbackImage {...sources} />}
    </span>
  );
}
