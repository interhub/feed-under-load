"use client";

import { Trouble } from "@/components/Trouble";
import { SCENE_PHOTOS } from "@/lib/scenePhotos";

export default function ErrorPage() {
  return (
    <Trouble
      title="Что-то пошло не так"
      text="Попробуйте ещё раз через минуту."
      photoUrl={SCENE_PHOTOS.unavailable}
    />
  );
}
