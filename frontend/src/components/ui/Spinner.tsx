export function Spinner({
  className = "h-4 w-4",
  decorative = false,
}: {
  className?: string;
  decorative?: boolean; // next to text that already says what is loading
}) {
  return (
    <span
      {...(decorative ? { "aria-hidden": true } : { role: "status", "aria-label": "Loading" })}
      className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
    />
  );
}

export function FullPageSpinner({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" className="flex flex-1 items-center justify-center gap-3 py-24 text-slate-500">
      <Spinner className="h-6 w-6" decorative />
      <span>{label}</span>
    </div>
  );
}
