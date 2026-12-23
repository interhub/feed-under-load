export type Author = {
  id: number;
  handle: string;
  name: string;
  avatarUrl: string;
};

export type Post = {
  id: number;
  text: string;
  mediaUrl: string;
  createdAt: string;
  author: Author;
  categories: string[];
};

export type Profile = Author & {
  bio: string;
  followersCount: number;
  isFollowing: boolean;
  coverUrl: string | null;
};

export type FeedPage = {
  items: Post[];
  nextCursor: string | null;
};

export type ProfilePageData = {
  profile: Profile;
  posts: FeedPage;
};

export type Comment = {
  id: number;
  authorName: string;
  text: string;
};

export type LoadResult<T> =
  | { kind: "ok"; data: T }
  | { kind: "not_found" }
  | { kind: "unauthorized" }
  | { kind: "unavailable" };
