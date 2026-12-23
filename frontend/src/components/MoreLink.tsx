import Link from "next/link";

export function MoreLink({ href }: { href: string }) {
  return (
    <p className="more">
      <Link href={href} prefetch={false} className="button">
        Показать ещё
      </Link>
    </p>
  );
}
