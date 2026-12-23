import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";

import { Comments } from "@/components/Comments";
import { PostArticle } from "@/components/PostArticle";
import { loadPost } from "@/lib/backend";
import { plainLines } from "@/lib/format";
import { readPageData } from "@/lib/pageData";

type PostPageProps = {
  params: Promise<{ id: string }>;
};

// The metadata and the page need the same data: one load per request
const readPost = cache((id: string) => readPageData(() => loadPost(id)));

export async function generateMetadata({ params }: PostPageProps): Promise<Metadata> {
  const result = await readPost((await params).id);
  if (result.kind !== "ok") {
    return {};
  }
  const [title, description] = plainLines(result.data.text);
  return { ...(title && { title }), ...(description && { description }) };
}

export default async function PostPage({ params }: PostPageProps) {
  const { id } = await params;
  const result = await readPost(id);
  if (result.kind !== "ok") {
    notFound();
  }

  return (
    <PostArticle post={result.data}>
      <Comments postId={result.data.id} />
    </PostArticle>
  );
}
