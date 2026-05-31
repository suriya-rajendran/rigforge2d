const STEPS = [
  ["01", "Upload", "Drop in a character image with a transparent or solid background."],
  ["02", "Detect", "The engine finds landmarks and builds a usable animation skeleton."],
  ["03", "Generate", "Nine movement and combat animations are created for the same rig."],
  ["04", "Enhance", "Choose effects and preview the result against multiple canvas backgrounds."],
  ["05", "Export", "Download GIFs, spritesheets, or metadata for your engine."],
];

export function HowItWorks() {
  return (
    <section id="how-it-works" className="bg-white px-5 py-20 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        <div className="grid gap-12 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <p className="text-sm font-bold uppercase tracking-[0.18em] text-neutral-500">Workflow</p>
            <h2 className="mt-3 text-4xl font-black tracking-tight text-neutral-950">
              From upload to usable game asset.
            </h2>
            <p className="mt-4 text-lg leading-8 text-neutral-600">
              The interface is built around the actual production sequence: import, inspect, animate,
              effect, export.
            </p>
          </div>

          <div className="rounded-lg border border-neutral-200">
            {STEPS.map(([n, title, desc]) => (
              <div key={n} className="grid gap-4 border-b border-neutral-200 p-6 last:border-b-0 sm:grid-cols-[4rem_1fr]">
                <span className="font-mono text-sm font-bold text-neutral-400">{n}</span>
                <div>
                  <h3 className="text-lg font-black text-neutral-950">{title}</h3>
                  <p className="mt-2 text-sm leading-7 text-neutral-600">{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
