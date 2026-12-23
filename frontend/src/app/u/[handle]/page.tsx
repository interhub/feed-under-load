import { cookies } from "next/headers";
import { notFound } from "next/navigation";

import { ProfileCard } from "@/components/ProfileCard";
import { loadProfile } from "@/lib/backend";
import { readPageData } from "@/lib/pageData";
import { SESSION_COOKIE_NAME } from "@/lib/session";

type ProfilePageProps = {
  params: Promise<{ handle: string }>;
  searchParams: Promise<{ subscribe?: string }>;
};

export default async function ProfilePage({ params, searchParams }: ProfilePageProps) {
  const { handle } = await params;
  const session = (await cookies()).get(SESSION_COOKIE_NAME)?.value;
  const result = await readPageData(() => loadProfile(handle, session));
  if (result.kind !== "ok") {
    notFound();
  }
  const hasSubscribeFailed = (await searchParams).subscribe === "failed";

  return <ProfileCard profile={result.data} hasSubscribeFailed={hasSubscribeFailed} />;
}
