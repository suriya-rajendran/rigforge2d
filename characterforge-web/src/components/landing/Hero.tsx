import Link from "next/link";
import { ArrowRight, CheckCircle2, Download, Layers, Play } from "lucide-react";

const stats = [
  ["9", "Animations"],
  ["9", "Effects"],
  ["27", "Body points"],
  ["GIF", "PNG export"],
];

export function Hero() {
  return (
    <section className="border-b border-neutral-200 bg-white">
      <div className="mx-auto grid max-w-7xl grid-cols-1 items-center gap-12 px-5 py-16 sm:px-6 lg:grid-cols-[1fr_0.92fr] lg:px-8 lg:py-24">
        <div className="max-w-3xl">
          <div className="mb-6 inline-flex items-center gap-2 rounded-md border border-neutral-200 bg-neutral-50 px-3 py-2 text-sm font-semibold text-neutral-700">
            <CheckCircle2 size={16} className="text-emerald-600" />
            AI sprite pipeline for game-ready characters
          </div>

          <h1 className="max-w-4xl text-5xl font-black tracking-tight text-neutral-950 sm:text-6xl lg:text-7xl">
            Turn character art into animated 2D sprites.
          </h1>

          <p className="mt-6 max-w-2xl text-lg leading-8 text-neutral-600">
            Upload one character image and generate movement, attack, hurt, death,
            visual effects, spritesheets, GIFs, and JSON metadata in a single studio.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              href="/studio"
              className="inline-flex h-12 items-center gap-2 rounded-md bg-neutral-950 px-5 text-sm font-bold text-white hover:bg-neutral-800"
            >
              Start animating
              <ArrowRight size={17} />
            </Link>
            <a
              href="#how-it-works"
              className="inline-flex h-12 items-center rounded-md border border-neutral-300 px-5 text-sm font-bold text-neutral-950 hover:bg-neutral-50"
            >
              View workflow
            </a>
          </div>

          <div className="mt-10 grid max-w-2xl grid-cols-2 gap-4 sm:grid-cols-4">
            {stats.map(([value, label]) => (
              <div key={label} className="border-l border-neutral-200 pl-4">
                <div className="text-2xl font-black text-neutral-950">{value}</div>
                <div className="mt-1 text-sm font-medium text-neutral-500">{label}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative">
          <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4 shadow-xl shadow-neutral-200/70">
            <div className="mb-4 flex items-center justify-between rounded-md border border-neutral-200 bg-white px-4 py-3">
              <div>
                <p className="text-sm font-bold text-neutral-950">Studio preview</p>
                <p className="text-xs text-neutral-500">Idle, run, jump, attack, export</p>
              </div>
              <div className="flex gap-2">
                <span className="h-3 w-3 rounded-full bg-red-400" />
                <span className="h-3 w-3 rounded-full bg-amber-400" />
                <span className="h-3 w-3 rounded-full bg-emerald-400" />
              </div>
            </div>

            <div className="grid gap-4 lg:grid-cols-[1fr_12rem]">
              <div className="rounded-md border border-neutral-200 bg-white p-6">
                <div className="mx-auto flex aspect-square max-w-[24rem] items-center justify-center rounded-md border border-dashed border-neutral-300 bg-[linear-gradient(45deg,#f4f4f5_25%,transparent_25%),linear-gradient(-45deg,#f4f4f5_25%,transparent_25%),linear-gradient(45deg,transparent_75%,#f4f4f5_75%),linear-gradient(-45deg,transparent_75%,#f4f4f5_75%)] bg-[length:24px_24px] bg-[position:0_0,0_12px,12px_-12px,-12px_0]">
                  <div className="relative h-56 w-32">
                    <div className="absolute left-1/2 top-2 h-12 w-12 -translate-x-1/2 rounded-full border-4 border-neutral-950 bg-white" />
                    <div className="absolute left-1/2 top-16 h-24 w-20 -translate-x-1/2 rounded-lg bg-neutral-950" />
                    <div className="absolute left-2 top-20 h-20 w-5 rotate-12 rounded-full bg-neutral-800" />
                    <div className="absolute right-2 top-20 h-20 w-5 -rotate-12 rounded-full bg-neutral-800" />
                    <div className="absolute bottom-0 left-8 h-24 w-6 rounded-full bg-neutral-800" />
                    <div className="absolute bottom-0 right-8 h-24 w-6 rounded-full bg-neutral-800" />
                  </div>
                </div>
              </div>

              <div className="space-y-3">
                {[
                  [Play, "9 animations"],
                  [Layers, "Effects stack"],
                  [Download, "Export assets"],
                ].map(([Icon, label]) => (
                  <div key={label as string} className="rounded-md border border-neutral-200 bg-white p-4">
                    <Icon size={18} className="mb-3 text-neutral-950" />
                    <p className="text-sm font-bold text-neutral-950">{label as string}</p>
                    <p className="mt-1 text-xs leading-5 text-neutral-500">Generated from one upload.</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
