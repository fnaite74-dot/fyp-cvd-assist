import type { Metadata } from "next";
import ColourIdentifier from "@/components/ColourIdentifier";

export const metadata: Metadata = {
  title: "Colour identification | CVD Assist",
  description: "Find the main colours in a photo, with names, HEX and RGB codes.",
};

export default function ColorIdPage() {
  return (
    <main id="main" tabIndex={-1} className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 focus:outline-none sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">Colour identification</h1>
        <p className="max-w-3xl text-body">
          Find the main colours in a photo, with a plain name, the colour family and the
          HEX and RGB codes. You can also click on the image to identify one colour.
        </p>
      </header>
      <ColourIdentifier />
    </main>
  );
}
