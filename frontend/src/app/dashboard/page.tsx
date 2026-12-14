import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";

export const metadata: Metadata = {
  title: "My saved results | CVD Assist",
  description: "Results you chose to save from the colour tools, in one place.",
};

export default function DashboardPage() {
  return (
    <main id="main" tabIndex={-1} className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8 focus:outline-none sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">My saved results</h1>
      </header>
      <Dashboard />
    </main>
  );
}
