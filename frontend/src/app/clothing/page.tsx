import type { Metadata } from "next";
import ClothingMatcher from "@/components/ClothingMatcher";

export const metadata: Metadata = {
  title: "Clothing colour matching | CVD Assist",
  description: "Find the colour of a garment and get matching colour suggestions.",
};

export default function ClothingPage() {
  return (
    <main id="main" tabIndex={-1} className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 focus:outline-none sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">Clothing colour matching</h1>
        <p className="max-w-3xl text-body">
          Upload a photo of one garment. The tool finds the garment, names its colour and suggests colours
          that go with it, with a warning if a pair may look too similar for your colour vision.
        </p>
      </header>
      <ClothingMatcher />
    </main>
  );
}
