import { LegalPage } from "@/components/legal/LegalPage";

export const metadata = {
  title: "Terms of Service - CharacterForge",
  description: "Terms of service for CharacterForge.",
};

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms of Service"
      intro="These Terms describe the expected use of CharacterForge and the animation assets generated through the studio."
      sections={[
        {
          title: "Use of the service",
          body: "CharacterForge is provided as a tool for converting character images into animated 2D sprite assets. You are responsible for how you use the tool and any assets you upload or export.",
        },
        {
          title: "Your content",
          body: "You must own or have sufficient rights to any images you upload. You retain responsibility for the legality, licensing, and distribution of generated assets.",
        },
        {
          title: "Generated output",
          body: "Generated animations, spritesheets, GIFs, and metadata are provided as-is. Review outputs before using them in a commercial project or game release.",
        },
        {
          title: "Availability",
          body: "The service may fail, timeout, or produce imperfect results depending on image quality, backend configuration, model behavior, and deployment limits.",
        },
        {
          title: "No warranty",
          body: "CharacterForge is provided without warranties of merchantability, fitness for a particular purpose, or uninterrupted availability.",
        },
      ]}
    />
  );
}
