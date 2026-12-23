import type { Metadata, Viewport } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { Decoration } from "@/components/Decoration";
import { TIER_SCRIPT } from "@/lib/tierScript";

import "./globals.css";

export const metadata: Metadata = {
  title: "Пруд: лента под нагрузкой",
  description: "Демо ленты подписок на FastAPI и Next.js",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#F7F0E4",
};

type RootLayoutProps = {
  children: ReactNode;
};

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="ru" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: TIER_SCRIPT }} />
      </head>
      <body>
        <header className="masthead">
          <Link href="/" prefetch={false} className="brand">
            Пруд
          </Link>
          <nav>
            <Link href="/feed" prefetch={false}>
              Моя лента
            </Link>
          </nav>
        </header>
        <main>{children}</main>
        <Decoration />
      </body>
    </html>
  );
}
