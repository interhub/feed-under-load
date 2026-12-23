import { Suspense } from "react";

import { subscribe } from "@/app/actions";
import { SubscribeButton } from "@/components/SubscribeButton";
import type { Profile } from "@/lib/types";

export function SubscribeForm({ profile }: { profile: Profile }) {
  if (profile.isFollowing) {
    return (
      <p className="subscribed" data-motion="pop">
        Вы подписаны
      </p>
    );
  }
  return (
    <form action={subscribe}>
      <input type="hidden" name="author_id" value={profile.id} />
      <input type="hidden" name="handle" value={profile.handle} />
      <Suspense>
        <SubscribeButton />
      </Suspense>
    </form>
  );
}
