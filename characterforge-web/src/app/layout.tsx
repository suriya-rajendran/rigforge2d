import type { Metadata } from "next";
import { SiteShell } from "@/components/layout/SiteShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "CharacterForge - AI 2D Character Animation Studio",
  description:
    "Upload labeled 2D character poses, generate first-pass game animations, refine the rig in Studio, and export GIFs, spritesheets, or JSON.",
  keywords: ["2D character animation", "AI skeleton", "sprite generator", "game assets", "rig editor", "character engine"],
  openGraph: {
    title: "CharacterForge",
    description: "Animator-assisted 2D character animation studio",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="h-full">
      <body className="min-h-full bg-white text-neutral-950 antialiased">
        <SiteShell>{children}</SiteShell>
      </body>
    </html>
  );
}
