import Link from "next/link";

type ServiceCardProps = {
  title: string;
  description: string;
  icon: string; // decorative emoji; the title carries the meaning
  status: string; // short status label, e.g. "Available"
  href?: string; // page link; without it the card is shown as text only
};

export default function ServiceCard({ title, description, icon, status, href }: ServiceCardProps) {
  return (
    <article className="group relative flex flex-col gap-3 rounded-lg border border-control bg-white p-5 focus-within:outline focus-within:outline-3 focus-within:outline-offset-2 focus-within:outline-brand motion-safe:transition-colors hover:bg-page">
      <div className="flex items-center gap-3">
        <span aria-hidden="true" className="flex h-11 w-11 shrink-0 items-center justify-center rounded-md border border-line bg-page text-2xl">
          {icon}
        </span>
        <h3 className="text-lg font-semibold text-ink">
        {href ? (
          // The ::after overlay makes the whole card clickable, while the link text stays the title.
            <Link href={href} className="underline decoration-1 underline-offset-4 after:absolute after:inset-0 focus:outline-none">
              {title}
            </Link>
          ) : (
            title
          )}
        </h3>
      </div>
      <p className="text-body">{description}</p>
      <p className="mt-auto flex items-center justify-between gap-3 pt-2 text-sm">
        {/* "Open" looks like a dark button; the whole card is the link (the title), so it is decorative. */}
        {href && <span aria-hidden="true" className="rounded-md bg-primary px-5 py-2 font-semibold text-white group-hover:bg-primary-dark">Open</span>}
        <span className="font-medium text-muted">{status}</span>
      </p>
    </article>
  );
}
