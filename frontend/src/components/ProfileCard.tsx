import { Avatar } from "@/components/Avatar";
import { Still } from "@/components/Still";
import { SubscribeForm } from "@/components/SubscribeForm";
import { bindShortWords, formatFollowers } from "@/lib/format";
import { titleClass } from "@/lib/titleClass";
import type { Profile } from "@/lib/types";

type ProfileCardProps = {
  profile: Profile;
  isOwnProfile: boolean;
  hasSubscribeFailed: boolean;
};

export function ProfileCard({ profile, isOwnProfile, hasSubscribeFailed }: ProfileCardProps) {
  return (
    <>
      <header className={profile.coverUrl ? "opening cover" : "opening cover cover-plain"}>
        {profile.coverUrl && <Still url={profile.coverUrl} />}
        <div className="over-photo">
          <div className="cover-row wrap">
            <Avatar name={profile.name} url={profile.avatarUrl} />
            <div>
              <h1 className={titleClass(profile.name)}>{profile.name}</h1>
              <p className="cover-facts">
                <span>@{profile.handle}</span>
                <span>{formatFollowers(profile.followersCount)}</span>
              </p>
            </div>
          </div>
        </div>
      </header>
      <section className="entry wrap" aria-label="Об авторе">
        <p className="entry-title bio">{bindShortWords(profile.bio)}</p>
        {!isOwnProfile && (
          <div className="subscribe">
            {hasSubscribeFailed && !profile.isFollowing && (
              <p className="alert" role="alert">
                Не получилось подписаться. Попробуйте ещё раз.
              </p>
            )}
            <SubscribeForm profile={profile} />
          </div>
        )}
      </section>
    </>
  );
}
