import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

export function AlertBanner({ type = "info", message, onClose }) {
  if (!message) return null;

  const styles = {
    error: "border-rose-500/40 bg-rose-950/60 text-rose-100",
    success: "border-emerald-500/40 bg-emerald-950/60 text-emerald-100",
    info: "border-sky-500/40 bg-sky-950/60 text-sky-100",
  }[type];

  const Icon = {
    error: AlertCircle,
    success: CheckCircle2,
    info: Info,
  }[type];

  return (
    <div
      role="alert"
      className={`flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm ${styles}`}
    >
      <div className="flex items-start gap-2.5">
        <Icon className="mt-0.5 h-4 w-4 shrink-0" />
        <span>{message}</span>
      </div>
      {onClose && (
        <button
          type="button"
          onClick={onClose}
          className="rounded p-0.5 opacity-75 hover:opacity-100"
          aria-label="Dismiss alert"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}
