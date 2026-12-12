import { Download, ExternalLink, Lock, X } from "lucide-react";

export function DocumentPreviewModal({
  open,
  documentItem,
  blobUrl,
  textContent,
  mimeType,
  canDownload,
  onDownload,
  onClose,
}) {
  if (!open || !documentItem) return null;

  const isImage = mimeType?.startsWith("image/");
  const isPdf = mimeType === "application/pdf";
  const isText = mimeType?.startsWith("text/plain");

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/85 p-4 backdrop-blur-sm">
      <div className="flex h-[85vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-slate-700 bg-slate-900 shadow-2xl">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-slate-900/95 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <Lock className="h-4 w-4 text-sky-400" />
            <div>
              <h3 className="text-sm font-semibold text-white">
                {documentItem.original_filename}
              </h3>
              <p className="text-xs text-slate-400">
                Authenticated Stream • {mimeType}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {canDownload && (
              <button
                type="button"
                onClick={onDownload}
                className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-500"
              >
                <Download className="h-3.5 w-3.5" />
                Download
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-700 bg-slate-800 p-1.5 text-slate-300 hover:bg-slate-700 hover:text-white"
              aria-label="Close preview"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-auto bg-slate-950 p-4">
          {isImage && blobUrl && (
            <div className="flex h-full items-center justify-center">
              <img
                src={blobUrl}
                alt={documentItem.original_filename}
                className="max-h-full max-w-full rounded-lg border border-slate-800 object-contain"
              />
            </div>
          )}

          {isPdf && blobUrl && (
            <iframe
              title={documentItem.original_filename}
              src={blobUrl}
              className="h-full w-full rounded-lg border border-slate-800 bg-white"
            />
          )}

          {isText && (
            <pre className="whitespace-pre-wrap rounded-xl border border-slate-800 bg-slate-900 p-5 font-mono text-sm leading-relaxed text-slate-200">
              {textContent}
            </pre>
          )}

          {!isImage && !isPdf && !isText && (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <ExternalLink className="h-10 w-10 text-sky-400" />
              <p className="mt-3 text-base font-medium text-white">
                Inline browser preview is unavailable for {mimeType}
              </p>
              <p className="mt-1 max-w-md text-sm text-slate-400">
                Access was verified server-side and logged in the audit chain.{" "}
                {canDownload
                  ? "Use the Download button above to open the file locally."
                  : "Your current permission is VIEW-only."}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
