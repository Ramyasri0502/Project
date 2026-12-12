import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, Eye, Share2, Trash2, Upload } from "lucide-react";
import { apiFetch } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { ConfirmModal } from "../components/ConfirmModal";
import { DocumentPreviewModal } from "../components/DocumentPreviewModal";
import { ShareModal } from "../components/ShareModal";
import { LoadingSpinner, StatusBadge } from "../components/StatusBadge";
import { useDocumentViewer } from "../hooks/useDocumentViewer";

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function MyDocumentsPage() {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [shareDoc, setShareDoc] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const viewer = useDocumentViewer();

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch("/api/documents/mine");
      setDocs(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    setError("");
    try {
      await apiFetch(`/api/documents/${deleteTarget.id}`, { method: "DELETE" });
      setSuccess(`Deleted "${deleteTarget.original_filename}".`);
      setDeleteTarget(null);
      await loadDocuments();
    } catch (err) {
      setError(err.message);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">My Documents</h1>
          <p className="mt-1 text-sm text-slate-400">
            All files default to private until you explicitly grant access.
          </p>
        </div>
        <Link
          to="/dashboard/upload"
          className="inline-flex items-center gap-2 rounded-xl bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
        >
          <Upload className="h-4 w-4" />
          Upload
        </Link>
      </div>

      <AlertBanner
        type="error"
        message={error || viewer.error}
        onClose={() => {
          setError("");
          viewer.setError("");
        }}
      />
      <AlertBanner
        type="success"
        message={success}
        onClose={() => setSuccess("")}
      />

      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
        {loading ? (
          <LoadingSpinner label="Loading your documents..." />
        ) : docs.length === 0 ? (
          <div className="p-12 text-center">
            <p className="text-sm text-slate-400">
              You have not uploaded any documents yet.
            </p>
            <Link
              to="/dashboard/upload"
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
            >
              Upload your first file
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/60 text-xs text-slate-400 uppercase">
                  <th className="px-5 py-3.5">File Name</th>
                  <th className="px-5 py-3.5">Type & Size</th>
                  <th className="px-5 py-3.5">Upload Date</th>
                  <th className="px-5 py-3.5">Sharing Status</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {docs.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-800/30">
                    <td className="px-5 py-4 font-medium text-white">
                      {doc.original_filename}
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-300">
                      <div>{doc.mime_type}</div>
                      <div className="text-slate-500">
                        {formatBytes(doc.file_size)}
                      </div>
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-400">
                      {new Date(doc.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-4">
                      {doc.is_shared ? (
                        <StatusBadge
                          status={`SHARED (${doc.share_count})`}
                          variant="SHARED"
                        />
                      ) : (
                        <StatusBadge status="PRIVATE" variant="PRIVATE" />
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          disabled={viewer.busyId === doc.id}
                          onClick={() => viewer.openView(doc, true)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                        >
                          <Eye className="h-3.5 w-3.5" />
                          View
                        </button>
                        <button
                          type="button"
                          disabled={viewer.busyId === doc.id}
                          onClick={() => viewer.triggerDownload(doc)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                        >
                          <Download className="h-3.5 w-3.5" />
                          Download
                        </button>
                        <button
                          type="button"
                          onClick={() => setShareDoc(doc)}
                          className="inline-flex items-center gap-1 rounded-lg border border-sky-500/40 bg-sky-500/15 px-2.5 py-1.5 text-xs font-semibold text-sky-300 hover:bg-sky-500/25"
                        >
                          <Share2 className="h-3.5 w-3.5" />
                          Share
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(doc)}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/10 px-2.5 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ShareModal
        open={Boolean(shareDoc)}
        documentItem={shareDoc}
        onClose={() => setShareDoc(null)}
        onChanged={loadDocuments}
      />

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Document Permanently"
        message={`Are you sure you want to delete "${deleteTarget?.original_filename}"? All active shares will terminate and the file will be removed from private storage.`}
        confirmLabel="Delete Document"
        loading={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleDeleteConfirm}
      />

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
