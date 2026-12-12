import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { apiFetch } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { LoadingSpinner, StatusBadge } from "../components/StatusBadge";

export function AuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [chainStatus, setChainStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAudit = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch("/api/audit");
      setLogs(data.items);
      setChainStatus(data.chain_status);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAudit();
  }, [loadAudit]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">
            Tamper-Evident Audit Logs
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Append-only SHA-256 hash chain protected by PostgreSQL triggers.
          </p>
        </div>
        <button
          type="button"
          onClick={loadAudit}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-slate-200 hover:bg-slate-800"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          Verify & Refresh
        </button>
      </div>

      <AlertBanner type="error" message={error} onClose={() => setError("")} />

      {chainStatus && (
        <div
          className={`flex flex-wrap items-center justify-between gap-4 rounded-2xl border p-5 ${
            chainStatus.valid
              ? "border-emerald-500/30 bg-emerald-950/30"
              : "border-rose-500/40 bg-rose-950/40"
          }`}
        >
          <div className="flex items-center gap-3">
            {chainStatus.valid ? (
              <ShieldCheck className="h-7 w-7 text-emerald-400" />
            ) : (
              <ShieldAlert className="h-7 w-7 text-rose-400" />
            )}
            <div>
              <h2 className="text-base font-semibold text-white">
                Hash Chain Status:{" "}
                <span
                  className={
                    chainStatus.valid ? "text-emerald-300" : "text-rose-300"
                  }
                >
                  {chainStatus.valid ? "VALID & INTACT" : "TAMPERING DETECTED"}
                </span>
              </h2>
              <p className="text-xs text-slate-300">
                {chainStatus.valid
                  ? `Verified ${chainStatus.total_entries} cryptographic SHA-256 chain entries.`
                  : chainStatus.reason}
              </p>
            </div>
          </div>
        </div>
      )}

      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
        {loading ? (
          <LoadingSpinner label="Verifying SHA-256 audit chain..." />
        ) : logs.length === 0 ? (
          <p className="p-12 text-center text-sm text-slate-400">
            No audit records found.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/60 text-xs text-slate-400 uppercase">
                  <th className="px-4 py-3.5">ID</th>
                  <th className="px-4 py-3.5">Actor</th>
                  <th className="px-4 py-3.5">Action</th>
                  <th className="px-4 py-3.5">Outcome</th>
                  <th className="px-4 py-3.5">Document / Details</th>
                  <th className="px-4 py-3.5">Timestamp (UTC)</th>
                  <th className="px-4 py-3.5">SHA-256 Hash</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {logs.map((entry) => (
                  <tr key={entry.id} className="hover:bg-slate-800/30">
                    <td className="px-4 py-3.5 font-mono text-xs text-slate-400">
                      #{entry.id}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-200">
                      {entry.actor_email || entry.actor_user_id || "Anonymous"}
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-white">
                      {entry.action}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={entry.outcome} />
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-300">
                      {entry.document_name && (
                        <div className="font-medium text-white">
                          {entry.document_name}
                        </div>
                      )}
                      {entry.target_email && (
                        <div className="text-sky-300">
                          Target: {entry.target_email}
                        </div>
                      )}
                      {entry.details && (
                        <div className="text-slate-400">{entry.details}</div>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-400">
                      {new Date(entry.created_at).toISOString()}
                    </td>
                    <td
                      className="px-4 py-3.5 font-mono text-xs text-sky-300"
                      title={entry.current_hash}
                    >
                      {entry.current_hash.slice(0, 14)}…
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
