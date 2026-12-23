import Link from "next/link";
import type { MouseEvent } from "react";

type MoreLinkProps = {
  href: string;
  isLoading: boolean;
  hasFailed: boolean;
  onClick: (event: MouseEvent<HTMLAnchorElement>) => void;
};

export function MoreLink({ href, isLoading, hasFailed, onClick }: MoreLinkProps) {
  return (
    <div className="more">
      <Link
        href={href}
        prefetch={false}
        className="button"
        aria-disabled={isLoading || undefined}
        onClick={onClick}
        data-motion="press"
      >
        {isLoading ? "Загружаем" : "Показать ещё"}
      </Link>
      {hasFailed && (
        <p className="more-error" role="alert">
          Не получилось загрузить посты. Попробуйте ещё раз.
        </p>
      )}
    </div>
  );
}
