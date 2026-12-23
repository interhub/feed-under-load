import { execFileSync } from "node:child_process";
import path from "node:path";

import { type APIRequestContext, type BrowserContext, expect, type Page } from "@playwright/test";

const ROOT = path.resolve(__dirname, "../..");

export const AUTHOR_HANDLE = "duck_walks";

let freshQueries = 0;

/** A new page cache entry: "limit" is part of the cache key and no page reads it. */
export function freshQuery(): string {
  freshQueries += 1;
  return `limit=${Date.now()}${freshQueries}`;
}

export function compose(args: string[], env: Record<string, string> = {}): string {
  return execFileSync("docker", ["compose", ...args], {
    cwd: ROOT,
    env: { ...process.env, ...env },
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  });
}

export function queryDatabase(sql: string): string {
  return compose(["exec", "-T", "postgres", "psql", "-U", "feed", "-d", "feed", "-tAc", sql]).trim();
}

export type DeviceSignals = { cores: number; memory?: number; saveData: boolean };

export const STRONG_DEVICE: DeviceSignals = { cores: 8, memory: 8, saveData: false };

export async function emulateDevice(context: BrowserContext, signals: DeviceSignals): Promise<void> {
  await context.addInitScript(({ cores, memory, saveData }) => {
    Object.defineProperty(navigator, "hardwareConcurrency", { get: () => cores });
    Object.defineProperty(navigator, "deviceMemory", { get: () => memory });
    Object.defineProperty(navigator, "connection", { get: () => ({ saveData }) });
  }, signals);
}

export async function countVisibleWords(page: Page): Promise<number> {
  const text = await page.locator("body").innerText();
  return text.split(/\s+/).filter((word) => /[\p{L}\p{N}]/u.test(word)).length;
}

export async function logIn(page: Page, name: string): Promise<void> {
  await page.goto("/");
  await page.getByRole("button", { name }).click();
  await expect(page).toHaveURL(/\/feed$/);
}

export async function readAuthorId(request: APIRequestContext): Promise<number> {
  const response = await request.get(`/api/users/${AUTHOR_HANDLE}`);
  const body = (await response.json()) as { id: number };
  return body.id;
}

/** Signs the context in and removes the subscription left by an earlier test. */
export async function prepareSubscriber(context: BrowserContext, userId: number): Promise<number> {
  const authorId = await readAuthorId(context.request);
  expect((await context.request.post("/api/session", { data: { user_id: userId } })).status()).toBe(204);
  expect((await context.request.delete(`/api/follows/author/${authorId}`)).status()).toBe(204);
  return authorId;
}

export function countFollows(userId: number, authorId: number): string {
  return queryDatabase(
    `select count(*) from author_follows where follower_id = ${userId} and author_id = ${authorId}`,
  );
}
