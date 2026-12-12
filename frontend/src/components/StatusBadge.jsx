export function StatusBadge({ status, variant = "default" }) {
  const styles = {
    VIEW: "border-sky-500/30 bg-sky-500/15 text-sky-300",
    DOWNLOAD: "border-emerald-500/30 bg-emerald-500/15 text-emerald-300",
    PRIVATE: "border-slate-600 bg-slate-800 text-slate-300",
    SHARED: "border-blue-500/30 bg-blue-500/15 text-blue-300",
    SUCCESS: "border-emerald-500/30 bg-emerald-500/15 text-emerald-300",
    DENIED: "border-rose-500/30 bg-rose-500/15 text-rose-300",
    FAILURE: "border-amber-500/30 bg-amber-500/15 text-amber-300",
    ADMIN: "border-indigo-500/30 bg-indigo-500/15 text-indigo-300",
    USER: "border-slate-600 bg-slate-800 text-slate-300",
    default: "border-slate-700 bg-slate-800 text-slate-200",
  };

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
        styles[variant] || styles[status] || styles.default
      }`}
    >
      {status}
    </span>
  );
}

export function LoadingSpinner({ label = "Loading..." }) {
  return (
    <div className="flex items-center justify-center gap-3 py-12 text-sm text-slate-400">
      <div className="h-5 w-5 animate-spin rounded-full border-2 border-slate-700 border-t-sky-400" />
      <span>{label}</span>
    </div>
  );
}
