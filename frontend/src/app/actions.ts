"use server";

import { revalidatePath } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { HANDLE_PATTERN, requestBackend } from "@/lib/backend";
import { SESSION_COOKIE_NAME } from "@/lib/session";

const LOGIN_PATH = "/?login=required";

function readSessionCookie(response: Response) {
  const cookie = response.headers
    .getSetCookie()
    .find((value) => value.startsWith(`${SESSION_COOKIE_NAME}=`));
  if (!cookie) {
    return null;
  }
  const [pair = "", ...attributes] = cookie.split(";").map((part) => part.trim());
  const maxAge = attributes.find((part) => part.toLowerCase().startsWith("max-age="));
  return {
    value: pair.slice(SESSION_COOKIE_NAME.length + 1),
    maxAge: maxAge ? Number(maxAge.split("=")[1]) : undefined,
    secure: attributes.some((part) => part.toLowerCase() === "secure"),
  };
}

export async function login(formData: FormData) {
  const userId = Number(formData.get("user_id"));
  const response = await requestBackend("/api/session", { body: { user_id: userId } });
  const session = response.ok ? readSessionCookie(response) : null;
  if (!session) {
    throw new Error(`Login failed with status ${response.status}`);
  }
  (await cookies()).set(SESSION_COOKIE_NAME, session.value, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: session.maxAge,
    secure: session.secure,
  });
  redirect("/feed");
}

export async function subscribe(formData: FormData) {
  const handle = String(formData.get("handle"));
  const session = (await cookies()).get(SESSION_COOKIE_NAME)?.value;
  if (!session) {
    redirect(LOGIN_PATH);
  }
  if (!HANDLE_PATTERN.test(handle)) {
    redirect("/");
  }

  let status: number | null = null;
  try {
    const response = await requestBackend("/api/follows", {
      session,
      body: { target_type: "author", target_id: Number(formData.get("author_id")) },
    });
    status = response.status;
  } catch (error) {
    console.error(`Subscribe failed: ${error instanceof Error ? error.name : "unknown"}`);
  }

  if (status === 401) {
    redirect(LOGIN_PATH);
  }
  if (status !== 204) {
    redirect(`/u/${handle}?subscribe=failed`);
  }
  revalidatePath(`/u/${handle}`);
}
