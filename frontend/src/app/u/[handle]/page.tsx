import { cookies } from "next/headers";
import { notFound } from "next/navigation";

import { PostList } from "@/components/PostList";
import { ProfileCard } from "@/components/ProfileCard";
import { authorPostsPath, loadProfilePage } from "@/lib/backend";
import { readPageData } from "@/lib/pageData";
import { readSessionUserId, SESSION_COOKIE_NAME } from "@/lib/session";

type ProfilePageProps = {
  params: Promise<{ handle: string }>;
  searchParams: Promise<{ subscribe?: string; cursor?: string }>;
};

export default async function ProfilePage({ params, searchParams }: ProfilePageProps) {
  const { handle } = await params;
  const { subscribe, cursor } = await searchParams;
  const session = (await cookies()).get(SESSION_COOKIE_NAME)?.value;
  const result = await readPageData(() => loadProfilePage(handle, cursor, session));
  if (result.kind !== "ok") {
    notFound();
  }
  const { profile, posts } = result.data;

  return (
    <>
      <ProfileCard
        profile={profile}
        isOwnProfile={readSessionUserId(session) === profile.id}
        hasSubscribeFailed={subscribe === "failed"}
      />
      <section className="wrap" aria-label="Посты автора">
        {posts.items.length > 0 ? (
          <PostList
            posts={posts.items}
            hasAuthors={false}
            nextPage={{
              cursor: posts.nextCursor,
              apiPath: authorPostsPath(profile.handle),
              pageHref: `/u/${profile.handle}`,
            }}
          />
        ) : (
          <p className="note">Пока ни одного поста.</p>
        )}
      </section>
    </>
  );
}
