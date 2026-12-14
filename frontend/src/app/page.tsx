import HomeIntro from "@/components/HomeIntro";
import ServiceCard from "@/components/ServiceCard";

const SERVICES = [
  {
    title: "Color identification",
    description: "Find the main colors in a photo, with plain names and HEX/RGB codes.",
    icon: "🎨",
    status: "Available",
    href: "/color-id",
  },
  {
    title: "Clothing color matching",
    description: "Get color combinations that go well with a piece of clothing.",
    icon: "👕",
    status: "Available",
    href: "/clothing",
  },
  {
    title: "Map and chart check",
    description: "Find colors in a map or chart that may be hard to tell apart, with safer alternatives.",
    icon: "📊",
    status: "Available",
    href: "/chart-check",
  },
  {
    title: "Color vision screening",
    description: "A short, non-diagnostic check that personalises the other tools.",
    icon: "👁️",
    status: "Available",
    href: "/screening",
  },
];

const STEPS = [
  { title: "Choose", text: "Upload a photo, a map or chart, or start the screening test." },
  { title: "Analyse", text: "The image is analysed in memory on the server and never stored." },
  { title: "Read the result", text: "Colour names, HEX and RGB codes, matching colours and plain advice." },
];

const PRIVACY = [
  "Images are processed in memory and never stored.",
  "Nothing is saved unless you choose “Save this result to my dashboard”.",
  "No account is used: saved results are linked to this browser only, through an anonymous ID.",
  "Your name stays in this browser only.",
];

export default function Home() {
  return (
    <main id="main" tabIndex={-1} className="flex w-full flex-col focus:outline-none">
      <HomeIntro />

      {/* About */}
      <section aria-labelledby="about-heading" className="border-b border-line bg-white">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-5 px-4 py-12 sm:px-6 sm:py-16">
          <p className="text-sm font-semibold uppercase tracking-wider text-muted">Assistive colour tools</p>
          <h2 id="about-heading" className="max-w-3xl text-3xl font-bold tracking-tight text-ink sm:text-4xl">
            What CVD Assist does
          </h2>
          <p className="max-w-2xl text-lg text-body">
            Tools that help people with color vision deficiency identify colors, match clothing and
            read color-coded maps and charts. This is an assistive tool, not a medical test.
          </p>
          <ul className="flex flex-wrap gap-2 text-sm font-medium text-ink">
            {["No account needed", "Images never stored", "Works on a phone"].map((t) => (
              <li key={t} className="flex items-center gap-1.5 rounded-md border border-control bg-page px-3 py-1">
                <span aria-hidden="true" className="font-bold text-ink">✓</span>{t}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <div className="mx-auto flex w-full max-w-6xl flex-col gap-14 px-4 py-12 sm:px-6">
        {/* Services */}
        <section aria-labelledby="services-heading" className="flex flex-col gap-5">
          <div className="flex flex-col gap-1">
            <h2 id="services-heading" className="text-2xl font-bold tracking-tight text-ink">Services</h2>
            <p className="text-body">Choose a tool. Each one takes three steps or fewer.</p>
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            {SERVICES.map((s) => (
              <ServiceCard key={s.title} {...s} />
            ))}
          </div>
        </section>

        {/* How it works */}
        <section aria-labelledby="how-heading" className="flex flex-col gap-5">
          <h2 id="how-heading" className="text-2xl font-bold tracking-tight text-ink">How it works</h2>
          <ol className="grid gap-5 sm:grid-cols-3">
            {STEPS.map((s, i) => (
              <li key={s.title} className="flex gap-4 rounded-lg border border-line bg-white p-5">
                <span aria-hidden="true" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary font-bold text-white">
                  {i + 1}
                </span>
                <div className="flex flex-col gap-1">
                  <h3 className="font-semibold text-ink"><span className="sr-only">Step {i + 1}: </span>{s.title}</h3>
                  <p className="text-body">{s.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        {/* Privacy promise */}
        <section aria-labelledby="privacy-heading" className="rounded-lg border border-line bg-white p-6 text-body">
          <h2 id="privacy-heading" className="flex items-center gap-2 text-2xl font-bold tracking-tight text-ink">
            <span aria-hidden="true">🔒</span>Our privacy promise
          </h2>
          <ul className="mt-3 flex flex-col gap-2">
            {PRIVACY.map((t) => (
              <li key={t} className="flex gap-2">
                <span aria-hidden="true" className="font-bold">✓</span>{t}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </main>
  );
}
