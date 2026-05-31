"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronLeft, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

export function Navbar() {
  const pathname = usePathname();
  const isStudio = pathname?.startsWith("/studio");

  return (
    <header className="shrink-0 sticky top-0 z-50 h-16 border-b border-neutral-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-full w-full max-w-7xl items-center justify-between px-5 sm:px-6 lg:px-8">
        <Link href={isStudio ? "/studio" : "/"} className="flex min-w-0 items-center gap-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-neutral-950 text-white">
            <Sparkles size={16} />
          </span>
          <span className="truncate text-base font-bold tracking-tight text-neutral-950">
            CharacterForge
          </span>
        </Link>

        {!isStudio && (
          <nav className="hidden items-center gap-8 md:flex">
            <a href="#features" className="text-sm font-semibold text-neutral-600 hover:text-neutral-950">
              Features
            </a>
            <a href="#how-it-works" className="text-sm font-semibold text-neutral-600 hover:text-neutral-950">
              How it works
            </a>
          </nav>
        )}

        <div className="flex items-center gap-2">
          {isStudio && (
            <Link
              href="/"
              className="inline-flex h-10 items-center gap-1.5 rounded-md px-3 text-sm font-semibold text-neutral-600 hover:bg-neutral-100 hover:text-neutral-950"
            >
              <ChevronLeft size={16} />
              Home
            </Link>
          )}
          <Link
            href="/studio"
            className={cn(
              "inline-flex h-10 items-center rounded-md px-4 text-sm font-bold transition-colors",
              isStudio
                ? "border border-neutral-300 bg-neutral-100 text-neutral-950"
                : "bg-neutral-950 text-white hover:bg-neutral-800",
            )}
          >
            {isStudio ? "Studio" : "Open Studio"}
          </Link>
        </div>
      </div>
    </header>
  );
}
