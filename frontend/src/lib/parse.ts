import type { Author, Comment, FeedPage, Post, Profile } from "@/lib/types";

type Fields = Record<string, unknown>;

function asFields(value: unknown): Fields {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new TypeError("Expected an object");
  }
  return value as Fields;
}

function asList(value: unknown): unknown[] {
  if (!Array.isArray(value)) {
    throw new TypeError("Expected a list");
  }
  return value;
}

function asText(value: unknown): string {
  if (typeof value !== "string") {
    throw new TypeError("Expected a string");
  }
  return value;
}

function asNumber(value: unknown): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new TypeError("Expected a number");
  }
  return value;
}

function parseAuthor(value: unknown): Author {
  const fields = asFields(value);
  return {
    id: asNumber(fields.id),
    handle: asText(fields.handle),
    name: asText(fields.name),
    avatarUrl: asText(fields.avatar_url),
  };
}

export function parsePost(value: unknown): Post {
  const fields = asFields(value);
  return {
    id: asNumber(fields.id),
    text: asText(fields.text),
    mediaUrl: asText(fields.media_url),
    createdAt: asText(fields.created_at),
    author: parseAuthor(fields.author),
    categories: asList(fields.categories).map((item) => asText(asFields(item).title)),
  };
}

export function parseProfile(value: unknown): Profile {
  const fields = asFields(value);
  if (typeof fields.is_following !== "boolean") {
    throw new TypeError("Expected a boolean");
  }
  return {
    ...parseAuthor(fields),
    bio: asText(fields.bio),
    followersCount: asNumber(fields.followers_count),
    isFollowing: fields.is_following,
    coverUrl: fields.cover_url === null ? null : asText(fields.cover_url),
  };
}

export function parseFeed(value: unknown): FeedPage {
  const fields = asFields(value);
  return {
    items: asList(fields.items).map(parsePost),
    nextCursor: fields.next_cursor === null ? null : asText(fields.next_cursor),
  };
}

/** Returns null when the service reports that comments are unavailable. */
export function parseComments(value: unknown): Comment[] | null {
  const fields = asFields(value);
  if (fields.status !== "ok") {
    return null;
  }
  return asList(fields.items).map((item) => {
    const comment = asFields(item);
    return {
      id: asNumber(comment.id),
      authorName: asText(comment.author_name),
      text: asText(comment.text),
    };
  });
}
