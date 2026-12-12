import { useCallback, useEffect, useState } from "react";
import { ShieldOff } from "lucide-react";
import { apiFetch } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { ConfirmModal } from "../components/ConfirmModal";
import { LoadingSpinner } from "../components/StatusBadge";

export function SharedByMePage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [revokeTarget, setRevokeTarget] = useState(null);
  const [revoking, setRevoking] = useState(false);

  const loadShares = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch("/api/documents/shared-by-me");
      setItems(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadShares();
  }, [loadShares]);

  const handlePermissionUpdate = async (item, nextPermission) => {
    setError("");
    setSuccess("");
    try {
      await apiFetch(
        `/api/documents/${item.document_id}/shares/${item.share_id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ permission: nextPermission }),
        }
      );
      setSuccess(
        `Updated ${item.recipient_email} to ${nextPermission} on "${item.original_filename}".`
      );
      await loadShares();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleConfirmRevoke = async () => {
    if (!revokeTarget) return;
    setRevoking(true);
    setError("");
    try {
      await apiFetch(
        `/api/documents/${revokeTarget.document_id}/shares/${revokeTarget.share_id}`,
        { method: "DELETE" }
      );
      setSuccess(
        `Immediately revoked ${revokeTarget.recipient_email}'s access to "${revokeTarget.original_filename}".`
      );
      setRevokeTarget(null);
      await loadShares();
    } catch (err) {
      setError(err.message);
    } finally {
      setRevoking(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Shared By Me</h1>
        <p className="mt-1 text-sm text-slate-400">
          Update permissions or immediately revoke recipient access at any
          time.
        </p>
      </div>

      <AlertBanner type="error" message={error} onClose={() => setError("")} />
      <AlertBanner
        type="success"
        message={success}
        onClose={() => setSuccess("")}
      />

      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
        {loading ? (
          <LoadingSpinner label="Loading active shares..." />
        ) : items.length === 0 ? (
          <p className="p-12 text-center text-sm text-slate-400">
            You have no active document shares.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/60 text-xs text-slate-400 uppercase">
                  <th className="px-5 py-3.5">Document</th>
                  <th className="px-5 py-3.5">Recipient</th>
                  <th className="px-5 py-3.5">Permission</th>
                  <th className="px-5 py-3.5">Sharing Date</th>
                  <th className="px-5 py-3.5 text-right">Revoke</th>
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
                        {item.recipient_name}
                      </div>
                      <div className="text-slate-400">
                        {item.recipient_email}
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <select
                        value={item.permission}
                        onChange={(e) =>
                          handlePermissionUpdate(item, e.target.value)
                        }
                        className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs font-semibold text-white focus:border-sky-500 focus:outline-none"
                      >
                        <option value="VIEW">VIEW</option>
                        <option value="DOWNLOAD">DOWNLOAD</option>
                      </select>
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-400">
                      {new Date(item.shared_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-4 text-right">
                      <button
                        type="button"
                        onClick={() => setRevokeTarget(item)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/15 px-3 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-500/25"
                      >
                        <ShieldOff className="h-3.5 w-3.5" />
                        Revoke Access
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmModal
        open={Boolean(revokeTarget)}
        title="Revoke Document Access"
        message={`Revoke ${revokeTarget?.recipient_email}'s access to "${revokeTarget?.original_filename}"? All future view and download requests will be rejected immediately.`}
        confirmLabel="Revoke Immediately"
        loading={revoking}
        onCancel={() => setRevokeTarget(null)}
        onConfirm={handleConfirmRevoke}
      />
    </div>
  );
}
