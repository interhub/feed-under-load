import { cookies } from "next/headers";
import Link from "next/link";
import { notFound } from "next/navigation";

import { MoreLink } from "@/components/MoreLink";
import { PostList } from "@/components/PostList";
import { Scene } from "@/components/Scene";
import { loadFeed } from "@/lib/backend";
import { readPageData } from "@/lib/pageData";
import { SCENE_PHOTOS } from "@/lib/scenePhotos";
import { SESSION_COOKIE_NAME } from "@/lib/session";

const TITLE = "Моя лента";

type FeedPageProps = {
  searchParams: Promise<{ cursor?: string }>;
};

export default async function MyFeedPage({ searchParams }: FeedPageProps) {
  const { cursor } = await searchParams;
  const session = (await cookies()).get(SESSION_COOKIE_NAME)?.value;
  const result = await readPageData(() => loadFeed(cursor, session));
  // A cursor the backend rejects is a missing page
  if (result.kind === "not_found") {
    notFound();
  }
  if (result.kind !== "ok") {
    return (
      <Scene title={TITLE} text="Войдите, и здесь соберутся посты ваших авторов." photoUrl={SCENE_PHOTOS.guestFeed}>
        <Link href="/" prefetch={false} className="button">
          Войти
        </Link>
      </Scene>
    );
  }

  const { items, nextCursor } = result.data;
  if (items.length === 0) {
    return (
      <Scene title={TITLE} text="Пока пусто. Начните с автора, который пишет о музыке." photoUrl={SCENE_PHOTOS.emptyFeed}>
        <Link href="/u/rehearsal" prefetch={false} className="button">
          Открыть «Репетицию»
        </Link>
      </Scene>
    );
  }

  return (
    <section className="wrap page-start">
      <h1 className="title">{TITLE}</h1>
      <PostList posts={items} isFirstOnPage />
      {nextCursor && <MoreLink href={`/feed?cursor=${encodeURIComponent(nextCursor)}`} />}
    </section>
  );
}
