import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "VeriClaim - Revue des dossiers",
  description: "Revue des decisions proposees sur les dossiers de sinistre automobile.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="fr">
      <body>{children}</body>
    </html>
  );
}
