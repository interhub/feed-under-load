import { notFound } from "next/navigation";

import { Comments } from "@/components/Comments";
import { PostArticle } from "@/components/PostArticle";
import { loadPost } from "@/lib/backend";
import { readPageData } from "@/lib/pageData";

type PostPageProps = {
  params: Promise<{ id: string }>;
};

export default async function PostPage({ params }: PostPageProps) {
  const { id } = await params;
  const result = await readPageData(() => loadPost(id));
  if (result.kind !== "ok") {
    notFound();
  }

  return (
    <>
      <PostArticle post={result.data} />
      <Comments postId={result.data.id} />
    </>
  );
}
