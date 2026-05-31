type Section = {
  title: string;
  body: string;
};

export function LegalPage({
  title,
  intro,
  sections,
}: {
  title: string;
  intro: string;
  sections: Section[];
}) {
  return (
    <main className="bg-white px-5 py-16 sm:px-6 lg:px-8">
      <article className="mx-auto max-w-3xl">
        <p className="text-sm font-bold uppercase tracking-[0.18em] text-neutral-500">Legal</p>
        <h1 className="mt-3 text-4xl font-black tracking-tight text-neutral-950 sm:text-5xl">
          {title}
        </h1>
        <p className="mt-5 text-lg leading-8 text-neutral-600">{intro}</p>

        <div className="mt-12 divide-y divide-neutral-200 rounded-lg border border-neutral-200">
          {sections.map((section) => (
            <section key={section.title} className="p-6">
              <h2 className="text-xl font-black text-neutral-950">{section.title}</h2>
              <p className="mt-3 text-base leading-8 text-neutral-600">{section.body}</p>
            </section>
          ))}
        </div>
      </article>
    </main>
  );
}
