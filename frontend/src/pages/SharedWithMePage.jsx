import { useCallback, useEffect, useState } from "react";
import { Download, Eye } from "lucide-react";
import { apiFetch } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { DocumentPreviewModal } from "../components/DocumentPreviewModal";
import { LoadingSpinner, StatusBadge } from "../components/StatusBadge";
import { useDocumentViewer } from "../hooks/useDocumentViewer";

export function SharedWithMePage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const viewer = useDocumentViewer();

  const loadShared = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch("/api/documents/shared-with-me");
      setItems(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadShared();
  }, [loadShared]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Shared With Me</h1>
        <p className="mt-1 text-sm text-slate-400">
          Every view and download is authorized against PostgreSQL on each
          request. Revoked shares lose access immediately.
        </p>
      </div>

      <AlertBanner
        type="error"
        message={error || viewer.error}
        onClose={() => {
          setError("");
          viewer.setError("");
        }}
      />

      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
        {loading ? (
          <LoadingSpinner label="Loading shared documents..." />
        ) : items.length === 0 ? (
          <p className="p-12 text-center text-sm text-slate-400">
            No documents are currently shared with you.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/60 text-xs text-slate-400 uppercase">
                  <th className="px-5 py-3.5">Document</th>
                  <th className="px-5 py-3.5">Owner</th>
                  <th className="px-5 py-3.5">Permission</th>
                  <th className="px-5 py-3.5">Date Shared</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {items.map((item) => (
                  <tr key={item.share_id} className="hover:bg-slate-800/30">
                    <td className="px-5 py-4 font-medium text-white">
                      {item.original_filename}
                    </td>
                    <td className="px-5 py-4 text-xs">
                      <div className="font-medium text-slate-200">
                        {item.owner_name}
                      </div>
                      <div className="text-slate-400">{item.owner_email}</div>
                    </td>
                    <td className="px-5 py-4">
                      <StatusBadge status={item.permission} />
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-400">
                      {new Date(item.shared_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          disabled={viewer.busyId === item.document_id}
                          onClick={() =>
                            viewer.openView(
                              item,
                              item.permission === "DOWNLOAD"
                            )
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                        >
                          <Eye className="h-3.5 w-3.5" />
                          View
                        </button>
                        {item.permission === "DOWNLOAD" && (
                          <button
                            type="button"
                            disabled={viewer.busyId === item.document_id}
                            onClick={() => viewer.triggerDownload(item)}
                            className="inline-flex items-center gap-1 rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-500"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Download
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <DocumentPreviewModal
        open={Boolean(viewer.previewDoc)}
        documentItem={viewer.previewDoc}
        blobUrl={viewer.previewUrl}
        textContent={viewer.textContent}
        mimeType={viewer.mimeType}
        canDownload={viewer.canDownload}
        onDownload={() => viewer.triggerDownload(viewer.previewDoc)}
        onClose={viewer.closePreview}
      />
    </div>
  );
}
