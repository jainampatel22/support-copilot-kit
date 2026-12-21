import type { Metadata } from "next";
import { AppProvider } from "@/components/app/AppContext";
import Sidebar from "@/components/app/Sidebar";
import PublicDemoNote from "@/components/app/PublicDemoNote";

export const metadata: Metadata = { title: "Dashboard · support-copilot-kit" };

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <AppProvider>
      <Sidebar />
      <div className="relative min-h-screen lg:pl-60">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-x-0 top-0 h-72 overflow-hidden"
          style={{
            background:
              "radial-gradient(40% 70% at 35% 0%, rgba(245,181,68,0.10), transparent 70%), radial-gradient(40% 70% at 70% 0%, rgba(110,182,242,0.12), transparent 70%)",
          }}
        />
        <main className="relative mx-auto max-w-[1280px] px-4 py-8 sm:px-8 lg:py-10">
          <PublicDemoNote />
          {children}
        </main>
        <footer className="relative mx-auto max-w-[1280px] px-4 pb-8 text-xs text-muted sm:px-8">
          Reference build for a fictional customer. Ledgerly and all fixture data are made up.
        </footer>
      </div>
    </AppProvider>
  );
}
