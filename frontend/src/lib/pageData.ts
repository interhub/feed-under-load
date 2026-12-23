import { headers } from "next/headers";

import type { LoadResult } from "@/lib/types";

export const PAGE_DATA_HEADER = "x-page-data";

export function encodePageData(result: LoadResult<unknown>): string {
  return Buffer.from(JSON.stringify(result)).toString("base64");
}

/**
 * Data already loaded by the middleware, or a direct load when there is none
 * (form submissions). The middleware always overwrites or removes the header.
 */
export async function readPageData<T>(
  loadDirectly: () => Promise<LoadResult<T>>,
): Promise<Exclude<LoadResult<T>, { kind: "unavailable" }>> {
  const encoded = (await headers()).get(PAGE_DATA_HEADER);
  const result = encoded
    ? (JSON.parse(Buffer.from(encoded, "base64").toString()) as LoadResult<T>)
    : await loadDirectly();
  if (result.kind === "unavailable") {
    throw new Error("Backend is unavailable");
  }
  return result;
}
