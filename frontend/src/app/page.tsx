import { notFound } from "next/navigation";

import { HomeHero } from "@/components/HomeHero";
import { MoreLink } from "@/components/MoreLink";
import { PostList } from "@/components/PostList";
import { loadLatestPosts } from "@/lib/backend";
import { readPageData } from "@/lib/pageData";

// Words left for post texts next to the hero and the login, shared between the posts
const HOME_WORD_BUDGET = 60;

type HomePageProps = {
  searchParams: Promise<{ login?: string; cursor?: string }>;
};

export default async function HomePage({ searchParams }: HomePageProps) {
  const { login, cursor } = await searchParams;
  const result = await readPageData(() => loadLatestPosts(cursor));
  if (result.kind !== "ok") {
    notFound();
  }

  const { items, nextCursor } = result.data;
  const wordsPerPost = Math.max(3, Math.floor(HOME_WORD_BUDGET / Math.max(1, items.length)));

  return (
    <>
      <HomeHero isLoginRequired={login === "required"} />
      <section>
        <h2>Свежие посты</h2>
        {items.length > 0 ? (
          <PostList posts={items} wordsPerPost={wordsPerPost} />
        ) : (
          <p className="note">Пока ни одного поста.</p>
        )}
        {nextCursor && <MoreLink href={`/?cursor=${encodeURIComponent(nextCursor)}`} />}
      </section>
    </>
  );
}
