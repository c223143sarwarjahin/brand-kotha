import type { Metadata, Viewport } from "next";

import { AppProviders } from "@/providers/app-providers";

import "./globals.css";

export const metadata: Metadata = {
  title: "BrandKotha — Creator & Brand Freelancing Marketplace",
  description:
    "Bangladesh's dedicated two-sided marketplace connecting content creators with authentic local brands.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-surface-page font-sans text-ink-900 antialiased">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
