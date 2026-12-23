import type { Metadata, Viewport } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { FONT_CLASSES } from "@/app/fonts";
import { StrongDeviceParts } from "@/components/StrongDeviceParts";
import { TIER_SCRIPT } from "@/lib/tierScript";
import { MotionRoot } from "@/motion";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "После семи: истории о городе, музыке и кухне",
    template: "%s | После семи",
  },
  description: "Вечерняя лента о городе, музыке, кухне и дороге. Демо подписок на FastAPI и Next.js",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0c0e0a",
};

type RootLayoutProps = {
  children: ReactNode;
};

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="ru" className={FONT_CLASSES} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: TIER_SCRIPT }} />
      </head>
      <body>
        <header className="masthead">
          <div className="wrap">
            <Link href="/" prefetch={false} className="brand">
              После семи
            </Link>
            <nav>
              <Link href="/feed" prefetch={false} className="link">
                Моя лента
              </Link>
            </nav>
          </div>
        </header>
        <main>{children}</main>
        <footer className="footer">
          <div className="wrap">
            <a href="https://github.com/interhub/feed-under-load" className="link">
              Исходный код
            </a>
            <a href="https://www.pexels.com" className="link">
              Фото: Pexels
            </a>
          </div>
        </footer>
        <StrongDeviceParts />
        <MotionRoot />
      </body>
    </html>
  );
}
