import { HomeHero } from "@/components/HomeHero";
import { PostList } from "@/components/PostList";
import { loadHomePosts } from "@/lib/backend";
import { readPageData } from "@/lib/pageData";

type HomePageProps = {
  searchParams: Promise<{ login?: string }>;
};

export default async function HomePage({ searchParams }: HomePageProps) {
  const isLoginRequired = (await searchParams).login === "required";
  const result = await readPageData(loadHomePosts);
  const posts = result.kind === "ok" ? result.data : [];

  return (
    <>
      <HomeHero isLoginRequired={isLoginRequired} />
      <section>
        <h2>Свежее из демо</h2>
        {posts.length > 0 ? (
          <PostList posts={posts} wordsPerPost={14} />
        ) : (
          <p className="note">Пока ни одного поста.</p>
        )}
      </section>
    </>
  );
}
