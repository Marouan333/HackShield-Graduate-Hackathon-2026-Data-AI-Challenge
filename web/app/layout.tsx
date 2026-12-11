import type { Metadata } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";
import "./globals.css";

// Geist (SIL Open Font License 1.1, see fonts/OFL.txt), latin subset, shipped in the repository so the
// screen builds and runs without Internet access.
const sans = localFont({
  src: "./fonts/Geist-Latin.woff2",
  weight: "100 900",
  variable: "--font-sans",
  display: "swap",
});
const mono = localFont({
  src: "./fonts/GeistMono-Latin.woff2",
  weight: "100 900",
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "VeriClaim - Revue des dossiers",
  description: "Revue des décisions proposées sur les dossiers de sinistre automobile.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="fr" className={`${sans.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
