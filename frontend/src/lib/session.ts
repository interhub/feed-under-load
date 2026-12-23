export const SESSION_COOKIE_NAME = "session";

/**
 * The user id written in the session token, without checking the signature.
 * Only for what the viewer sees: access is decided by the backend.
 */
export function readSessionUserId(token: string | undefined): number | null {
  const [payload = ""] = (token ?? "").split(".");
  const userId = Number(Buffer.from(payload, "base64url").toString());
  return Number.isSafeInteger(userId) && userId > 0 ? userId : null;
}
