import Link from "next/link";
import { ArrowRight } from "lucide-react";

export function CTA() {
  return (
    <section className="bg-neutral-950 px-5 py-16 text-white sm:px-6 lg:px-8">
      <div className="mx-auto flex max-w-7xl flex-col gap-8 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-sm font-bold uppercase tracking-[0.18em] text-neutral-400">Ready</p>
          <h2 className="mt-3 text-4xl font-black tracking-tight">
            Build your first animated sprite.
          </h2>
          <p className="mt-4 max-w-2xl text-base leading-7 text-neutral-300">
            Open the studio, upload a character image, preview every animation, and export the assets.
          </p>
        </div>
        <Link
          href="/studio"
          className="inline-flex h-12 w-fit items-center gap-2 rounded-md bg-white px-5 text-sm font-bold text-neutral-950 hover:bg-neutral-100"
        >
          Open Studio
          <ArrowRight size={17} />
        </Link>
      </div>
    </section>
  );
}
