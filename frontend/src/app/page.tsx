import Link from "next/link";
import { notFound } from "next/navigation";

import { HomeEntry } from "@/components/HomeEntry";
import { LeadPost } from "@/components/LeadPost";
import { MoreLink } from "@/components/MoreLink";
import { PostList } from "@/components/PostList";
import { loadLatestPosts } from "@/lib/backend";
import { readPageData } from "@/lib/pageData";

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
  const [leadPost, ...olderPosts] = items;

  return (
    <>
      {leadPost ? <LeadPost post={leadPost} /> : <p className="wrap page-start note">Пока ни одного поста.</p>}
      {cursor ? (
        <section className="entry wrap">
          <h1 className="entry-title">Более ранние посты</h1>
          <Link href="/" prefetch={false} className="button button-quiet">
            К свежим
          </Link>
        </section>
      ) : (
        <HomeEntry isLoginRequired={login === "required"} />
      )}
      <section className="wrap" aria-label="Посты">
        {olderPosts.length > 0 && <PostList posts={olderPosts} />}
        {nextCursor && <MoreLink href={`/?cursor=${encodeURIComponent(nextCursor)}`} />}
      </section>
    </>
  );
}
