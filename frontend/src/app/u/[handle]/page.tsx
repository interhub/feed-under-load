import type { Metadata } from "next";
import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { cache } from "react";

import { PostList } from "@/components/PostList";
import { ProfileCard } from "@/components/ProfileCard";
import { authorPostsPath, loadProfilePage } from "@/lib/backend";
import { plainLines } from "@/lib/format";
import { readPageData } from "@/lib/pageData";
import { readSessionUserId, SESSION_COOKIE_NAME } from "@/lib/session";

type ProfilePageProps = {
  params: Promise<{ handle: string }>;
  searchParams: Promise<{ subscribe?: string; cursor?: string }>;
};

// The metadata and the page need the same data: one load per request
const readProfilePage = cache((handle: string, cursor?: string, session?: string) =>
  readPageData(() => loadProfilePage(handle, cursor, session)),
);

async function readRequest({ params, searchParams }: ProfilePageProps) {
  const { handle } = await params;
  const { subscribe, cursor } = await searchParams;
  const session = (await cookies()).get(SESSION_COOKIE_NAME)?.value;
  const result = await readProfilePage(handle, cursor, session);
  return { result, subscribe, session };
}

export async function generateMetadata(props: ProfilePageProps): Promise<Metadata> {
  const { result } = await readRequest(props);
  if (result.kind !== "ok") {
    return {};
  }
  const { name, bio } = result.data.profile;
  const description = plainLines(bio).join(" ");
  if (!description) {
    return { title: name };
  }
  const phrase = description.replace(/\.$/, "");
  return { title: `${name}: ${phrase.charAt(0).toLocaleLowerCase("ru-RU")}${phrase.slice(1)}`, description };
}

export default async function ProfilePage(props: ProfilePageProps) {
  const { result, subscribe, session } = await readRequest(props);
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
