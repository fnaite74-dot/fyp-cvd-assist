import BackendStatus from "./BackendStatus";

/** Site footer on every page: the "not a medical diagnosis" line and the server status. */
export default function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-line bg-white">
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-3 px-4 py-4 text-sm text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="flex max-w-xl flex-col gap-0.5">
          <p className="font-semibold text-ink">CVD Assist is an assistive tool, not a medical diagnosis.</p>
          <p>Images are processed in memory and never stored.</p>
          <p>Final Year Project, APU, 2026</p>
        </div>
        <div className="sm:max-w-sm">
          <BackendStatus />
        </div>
      </div>
    </footer>
  );
}
