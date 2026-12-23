import { Trouble } from "@/components/Trouble";
import { SCENE_PHOTOS } from "@/lib/scenePhotos";

export default function NotFound() {
  return (
    <Trouble
      title="Здесь пусто"
      text="Такой страницы нет. Возможно, пост удалили."
      photoUrl={SCENE_PHOTOS.notFound}
    />
  );
}
