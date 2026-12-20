import type { Metadata } from "next";
import Nav from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "Support Copilot",
  description: "Grounded support copilot with citations, an answerability guard and PII redaction.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <Nav />
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</main>
        <footer className="mx-auto max-w-7xl px-4 pb-8 text-xs text-zinc-500 sm:px-6">
          Reference build for a fictional customer. Ledgerly and all fixture data are made up.
        </footer>
      </body>
    </html>
  );
}
