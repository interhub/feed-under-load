import Link from "next/link";

export function MoreLink({ href }: { href: string }) {
  return (
    <Link href={href} prefetch={false} className="button button-quiet">
      Ещё
    </Link>
  );
}
