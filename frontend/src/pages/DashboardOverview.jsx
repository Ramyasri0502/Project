import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, FileText, Inbox, Send, Upload } from "lucide-react";
import { apiFetch } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { LoadingSpinner, StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";

export function DashboardOverview() {
  const { user } = useAuth();
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await apiFetch("/api/documents/overview");
        if (active) setOverview(data);
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <LoadingSpinner label="Loading security overview..." />;

  const cards = [
    {
      label: "Total Documents",
      value: overview?.total_documents ?? 0,
      icon: FileText,
      to: "/dashboard/documents",
    },
    {
      label: "Shared By Me",
      value: overview?.shared_documents ?? 0,
      icon: Send,
      to: "/dashboard/shared-by-me",
    },
    {
      label: "Shared With Me",
      value: overview?.shared_with_me_count ?? 0,
      icon: Inbox,
      to: "/dashboard/shared-with-me",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">
            Welcome back, {user?.full_name}
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Monitor your encrypted document vault and real-time audit trail.
          </p>
        </div>
        <Link
          to="/dashboard/upload"
          className="inline-flex items-center gap-2 rounded-xl bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-sky-500"
        >
          <Upload className="h-4 w-4" />
          Upload Document
        </Link>
      </div>

      <AlertBanner type="error" message={error} onClose={() => setError("")} />

      <div className="grid gap-4 sm:grid-cols-3">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <Link
              key={c.label}
              to={c.to}
              className="rounded-2xl border border-slate-800 bg-slate-900 p-5 transition hover:border-sky-500/40"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-slate-400">
                  {c.label}
                </span>
                <div className="rounded-xl bg-sky-500/15 p-2 text-sky-400">
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-3xl font-bold text-white">{c.value}</p>
            </Link>
          );
        })}
      </div>

      <section className="rounded-2xl border border-slate-800 bg-slate-900 p-6">
        <div className="flex items-center justify-between border-b border-slate-800 pb-4">
          <div className="flex items-center gap-2.5">
            <Activity className="h-5 w-5 text-sky-400" />
            <h2 className="text-base font-semibold text-white">
              Recent Security Activity
            </h2>
          </div>
          <Link
            to="/dashboard/audit"
            className="text-xs font-semibold text-sky-400 hover:text-sky-300"
          >
            View full audit log →
          </Link>
        </div>

        {!overview?.recent_activities?.length ? (
          <p className="py-8 text-center text-sm text-slate-400">
            No audit activity recorded yet.
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs text-slate-400 uppercase">
                  <th className="py-2.5 pr-4">Action</th>
                  <th className="py-2.5 pr-4">Outcome</th>
                  <th className="py-2.5 pr-4">Document</th>
                  <th className="py-2.5">Timestamp (UTC)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {overview.recent_activities.map((item) => (
                  <tr key={item.id}>
                    <td className="py-3 pr-4 font-medium text-white">
                      {item.action}
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={item.outcome} />
                    </td>
                    <td className="py-3 pr-4 text-slate-300">
                      {item.document_name || item.details || "—"}
                    </td>
                    <td className="py-3 text-xs text-slate-400">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
