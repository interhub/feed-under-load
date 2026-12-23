import { Illustration } from "@/components/Illustration";
import { SubscribeForm } from "@/components/SubscribeForm";
import { shorten } from "@/lib/format";
import type { Profile } from "@/lib/types";

type ProfileCardProps = {
  profile: Profile;
  isOwnProfile: boolean;
  hasSubscribeFailed: boolean;
};

export function ProfileCard({ profile, isOwnProfile, hasSubscribeFailed }: ProfileCardProps) {
  return (
    <section className="hero">
      <div>
        <h1>{profile.name}</h1>
        <p className="meta">
          @{profile.handle} · подписчиков: {profile.followersCount.toLocaleString("ru-RU")}
        </p>
        <p className="lead">{shorten(profile.bio, 40)}</p>
        {!isOwnProfile && <SubscribeForm profile={profile} />}
        {hasSubscribeFailed && !isOwnProfile && !profile.isFollowing && (
          <p className="note" role="alert">
            Не получилось подписаться. Попробуйте ещё раз.
          </p>
        )}
      </div>
      <Illustration name="author" width={320} height={320} />
    </section>
  );
}
