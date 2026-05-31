import { Cpu, Download, Layers, ShieldCheck, Wand2, Zap } from "lucide-react";

const FEATURES = [
  {
    icon: Cpu,
    title: "Skeleton detection",
    desc: "Detects body landmarks and falls back to a center-column rig for cloaks, robes, and hooded characters.",
  },
  {
    icon: Layers,
    title: "Animation pack",
    desc: "Idle, walk, run, jump, dash, attack, hurt, and death motions generated from one static upload.",
  },
  {
    icon: Wand2,
    title: "Visual effects",
    desc: "Apply aura, fire, ice, electric, dark, holy, ghost, blood, and smoke as reusable effects.",
  },
  {
    icon: Download,
    title: "One-click export",
    desc: "Download GIF previews, PNG spritesheets, and JSON metadata for your game pipeline.",
  },
  {
    icon: Zap,
    title: "Fast iteration",
    desc: "Preview animations immediately and switch states without leaving the studio workspace.",
  },
  {
    icon: ShieldCheck,
    title: "Game-engine ready",
    desc: "Outputs are structured for Unity, Godot, Phaser, web games, and sprite-based prototypes.",
  },
];

export function Features() {
  return (
    <section id="features" className="bg-neutral-50 px-5 py-20 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        <div className="max-w-2xl">
          <p className="text-sm font-bold uppercase tracking-[0.18em] text-neutral-500">Features</p>
          <h2 className="mt-3 text-4xl font-black tracking-tight text-neutral-950">
            The whole character pipeline in one place.
          </h2>
          <p className="mt-4 text-lg leading-8 text-neutral-600">
            Replace manual rigging, frame setup, effect passes, and export prep with one focused studio.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div key={title} className="rounded-lg border border-neutral-200 bg-white p-6 shadow-sm">
              <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-md bg-neutral-950 text-white">
                <Icon size={20} />
              </div>
              <h3 className="text-lg font-black text-neutral-950">{title}</h3>
              <p className="mt-3 text-sm leading-7 text-neutral-600">{desc}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
