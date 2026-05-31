import { StudioLayout } from "@/components/studio/StudioLayout";

export const metadata = {
  title: "Studio - CharacterForge",
  description: "Upload a character and generate animated sprites",
};

export default function StudioPage() {
  return (
    <main className="h-full overflow-hidden bg-neutral-50">
      <StudioLayout />
    </main>
  );
}
