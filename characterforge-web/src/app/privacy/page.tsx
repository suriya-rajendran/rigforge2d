import { LegalPage } from "@/components/legal/LegalPage";

export const metadata = {
  title: "Privacy Policy - CharacterForge",
  description: "Privacy policy for CharacterForge.",
};

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Privacy Policy"
      intro="This Privacy Policy explains how CharacterForge handles information when you use the website and animation studio."
      sections={[
        {
          title: "Information you provide",
          body: "When you upload a character image, the application sends that file to the local or configured CharacterForge API so it can generate animations, previews, and exports. Do not upload content you do not have permission to use.",
        },
        {
          title: "Generated assets",
          body: "Generated previews, spritesheets, GIFs, metadata, and related processing files may be stored by the configured backend so the studio can display and export them during your session.",
        },
        {
          title: "Analytics and accounts",
          body: "This project does not include user accounts, payment processing, or third-party analytics by default. If you deploy it with additional services, document those services before launch.",
        },
        {
          title: "Data security",
          body: "Use HTTPS, limit backend storage access, and configure retention rules for uploaded and generated files before offering the service publicly.",
        },
        {
          title: "Contact",
          body: "For privacy questions, contact the site owner or deployment maintainer responsible for your CharacterForge installation.",
        },
      ]}
    />
  );
}
