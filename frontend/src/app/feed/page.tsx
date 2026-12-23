import { cookies } from "next/headers";
import Link from "next/link";
import { notFound } from "next/navigation";

import { Illustration } from "@/components/Illustration";
import { MoreLink } from "@/components/MoreLink";
import { PostList } from "@/components/PostList";
import { loadFeed } from "@/lib/backend";
import { readPageData } from "@/lib/pageData";
import { SESSION_COOKIE_NAME } from "@/lib/session";

// Words left for post texts on one screen, shared between the posts of a page
const FEED_WORD_BUDGET = 90;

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
      <section>
        <h1>Моя лента</h1>
        <p className="lead">Войдите, и здесь появятся ваши авторы.</p>
        <Link href="/" prefetch={false} className="button">
          Войти
        </Link>
      </section>
    );
  }

  const { items, nextCursor } = result.data;
  const wordsPerPost = Math.max(3, Math.floor(FEED_WORD_BUDGET / Math.max(1, items.length)));

  return (
    <section>
      <h1>Моя лента</h1>
      {items.length > 0 ? (
        <PostList posts={items} wordsPerPost={wordsPerPost} />
      ) : (
        <>
          <p className="lead">Пока пусто. Подпишитесь на кого-нибудь.</p>
          <Link href="/u/duck_walks" prefetch={false} className="button">
            Утка на прогулке
          </Link>
          <Illustration name="empty-feed" width={400} height={300} />
        </>
      )}
      {nextCursor && <MoreLink href={`/feed?cursor=${encodeURIComponent(nextCursor)}`} />}
    </section>
  );
}
