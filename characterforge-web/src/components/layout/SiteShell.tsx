 "use client";

import { usePathname } from "next/navigation";
import { Footer } from "./Footer";
import { Navbar } from "./Navbar";
import { cn } from "@/lib/utils";

export function SiteShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isStudio = pathname?.startsWith("/studio");

  return (
    <div
      className={cn(
        "flex flex-col bg-white text-neutral-950",
        isStudio ? "h-dvh overflow-hidden" : "min-h-dvh",
      )}
    >
      <Navbar />
      <div className={cn("flex-1 min-h-0", isStudio && "overflow-hidden")}>
        {children}
      </div>
      {!isStudio && <Footer />}
    </div>
  );
}
