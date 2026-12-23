import { Trouble } from "@/components/Trouble";
import { SCENE_PHOTOS } from "@/lib/scenePhotos";

export default function UnavailablePage() {
  return (
    <Trouble
      title="Сервер не ответил"
      text="Подождите минуту, вернитесь на главную и попробуйте ещё раз."
      photoUrl={SCENE_PHOTOS.unavailable}
    />
  );
}
