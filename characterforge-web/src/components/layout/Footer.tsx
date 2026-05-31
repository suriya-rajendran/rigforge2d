import Link from "next/link";
import { Sparkles } from "lucide-react";

const links = [
  { href: "/privacy", label: "Privacy Policy" },
  { href: "/terms", label: "Terms of Service" },
];

export function Footer() {
  return (
    <footer className="shrink-0 border-t border-neutral-200 bg-white px-5 py-3 sm:px-6 lg:px-8">
      <div className="mx-auto flex max-w-7xl flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <Link href="/" className="flex items-center gap-3">
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-neutral-950 text-white">
            <Sparkles size={14} />
          </span>
          <span className="text-sm font-bold text-neutral-950">CharacterForge</span>
        </Link>

        <p className="text-xs sm:text-sm text-neutral-500">
          © {new Date().getFullYear()} CharacterForge. Production-ready 2D sprite automation.
        </p>

        <nav aria-label="Legal links" className="flex flex-wrap gap-5 text-xs sm:text-sm font-semibold text-neutral-500">
          {links.map((link) => (
            <Link key={link.href} href={link.href} className="hover:text-neutral-950">
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </footer>
  );
}
