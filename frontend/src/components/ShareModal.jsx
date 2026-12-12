import { useCallback, useEffect, useState } from "react";
import { Share2, Trash2, UserPlus, X } from "lucide-react";
import { apiFetch } from "../api/client";
import { AlertBanner } from "./AlertBanner";

export function ShareModal({ open, documentItem, onClose, onChanged }) {
  const [shares, setShares] = useState([]);
  const [email, setEmail] = useState("");
  const [permission, setPermission] = useState("VIEW");
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadShares = useCallback(async () => {
    if (!documentItem) return;
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch(`/api/documents/${documentItem.id}/shares`);
      setShares(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [documentItem]);

  useEffect(() => {
    if (open && documentItem) {
      setEmail("");
      setPermission("VIEW");
      setSuccess("");
      loadShares();
    }
  }, [open, documentItem, loadShares]);

  if (!open || !documentItem) return null;

  const handleCreateShare = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    setSuccess("");
    try {
      await apiFetch(`/api/documents/${documentItem.id}/shares`, {
        method: "POST",
        body: JSON.stringify({ recipient_email: email.trim(), permission }),
      });
      setEmail("");
      setSuccess("Access granted and recorded in audit trail.");
      await loadShares();
      onChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handlePermissionChange = async (shareId, nextPermission) => {
    setError("");
    setSuccess("");
    try {
      await apiFetch(`/api/documents/${documentItem.id}/shares/${shareId}`, {
        method: "PATCH",
        body: JSON.stringify({ permission: nextPermission }),
      });
      setSuccess(`Updated permission to ${nextPermission}.`);
      await loadShares();
      onChanged?.();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRevoke = async (shareId) => {
    setError("");
    setSuccess("");
    try {
      await apiFetch(`/api/documents/${documentItem.id}/shares/${shareId}`, {
        method: "DELETE",
      });
      setSuccess("Access revoked immediately.");
      await loadShares();
      onChanged?.();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
      <div className="w-full max-w-2xl rounded-2xl border border-slate-700 bg-slate-900 p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-slate-800 pb-4">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-sky-500/15 p-2.5 text-sky-400">
              <Share2 className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-white">Manage Access</h3>
              <p className="text-sm text-slate-400">
                {documentItem.original_filename}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-700 bg-slate-800 p-1.5 text-slate-300 hover:bg-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4 space-y-4">
          <AlertBanner type="error" message={error} onClose={() => setError("")} />
          <AlertBanner
            type="success"
            message={success}
            onClose={() => setSuccess("")}
          />

          <form
            onSubmit={handleCreateShare}
            className="grid gap-3 rounded-xl border border-slate-800 bg-slate-950/60 p-4 sm:grid-cols-[1fr_150px_auto]"
          >
            <input
              type="email"
              required
              placeholder="Recipient registered email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
            />
            <select
              value={permission}
              onChange={(e) => setPermission(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
            >
              <option value="VIEW">VIEW only</option>
              <option value="DOWNLOAD">DOWNLOAD</option>
            </select>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
            >
              <UserPlus className="h-4 w-4" />
              {submitting ? "Sharing..." : "Grant"}
            </button>
          </form>

          <div>
            <h4 className="mb-2 text-xs font-semibold tracking-wider text-slate-400 uppercase">
              Active Recipients
            </h4>
            {loading ? (
              <p className="py-4 text-sm text-slate-400">Loading active shares...</p>
            ) : shares.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-800 py-6 text-center text-sm text-slate-400">
                This document is private. No active shares exist.
              </p>
            ) : (
              <div className="divide-y divide-slate-800 rounded-xl border border-slate-800 bg-slate-950/40">
                {shares.map((s) => (
                  <div
                    key={s.id}
                    className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
                  >
                    <div>
                      <p className="text-sm font-medium text-white">
                        {s.recipient_name}
                      </p>
                      <p className="text-xs text-slate-400">{s.recipient_email}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <select
                        value={s.permission}
                        onChange={(e) =>
                          handlePermissionChange(s.id, e.target.value)
                        }
                        className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-white focus:border-sky-500 focus:outline-none"
                      >
                        <option value="VIEW">VIEW</option>
                        <option value="DOWNLOAD">DOWNLOAD</option>
                      </select>
                      <button
                        type="button"
                        onClick={() => handleRevoke(s.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/10 px-2.5 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Revoke
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
