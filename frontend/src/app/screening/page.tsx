import type { Metadata } from "next";
import Screening from "@/components/Screening";

export const metadata: Metadata = {
  title: "Colour vision screening | CVD Assist",
  description: "A short, non-diagnostic colour vision screening that can personalise the other tools.",
};

export default function ScreeningPage() {
  return (
    <main id="main" tabIndex={-1} className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8 focus:outline-none sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">Colour vision screening</h1>
        <p className="max-w-3xl text-body">
          A short dot-plate check that may show a possible colour vision tendency. You can use the result to set a
          profile for the clothing and chart tools.
        </p>
      </header>
      <Screening />
    </main>
  );
}
