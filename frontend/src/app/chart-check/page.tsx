import type { Metadata } from "next";
import ChartChecker from "@/components/ChartChecker";

export const metadata: Metadata = {
  title: "Map and chart check | CVD Assist",
  description: "Find colours in a map or chart that may be hard to tell apart.",
};

export default function ChartCheckPage() {
  return (
    <main id="main" tabIndex={-1} className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 focus:outline-none sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">Map and chart check</h1>
        <p className="max-w-3xl text-body">
          Upload a map or chart. The tool lists its colours, shows how it may look with colour vision
          deficiency, and points out colour pairs that may be hard to tell apart.
        </p>
      </header>
      <ChartChecker />
    </main>
  );
}
