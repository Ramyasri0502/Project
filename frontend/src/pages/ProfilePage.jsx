import { useNavigate } from "react-router-dom";
import { LogOut, ShieldCheck, UserCircle2 } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";

export function ProfilePage() {
  const { user, expiresAt, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Account Profile</h1>
        <p className="mt-1 text-sm text-slate-400">
          Identity and server-side session metadata verified by FastAPI.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div className="flex items-center gap-4">
            <div className="rounded-2xl bg-sky-500/15 p-3 text-sky-400">
              <UserCircle2 className="h-9 w-9" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-white">{user?.full_name}</h2>
              <p className="text-sm text-slate-400">{user?.email}</p>
            </div>
          </div>
          <StatusBadge status={user?.role} variant={user?.role} />
        </div>

        <dl className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
            <dt className="text-xs font-semibold text-slate-400 uppercase">
              User ID
            </dt>
            <dd className="mt-1 break-all font-mono text-xs text-slate-200">
              {user?.id}
            </dd>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
            <dt className="text-xs font-semibold text-slate-400 uppercase">
              Account Status
            </dt>
            <dd className="mt-1 flex items-center gap-1.5 text-sm font-medium text-emerald-300">
              <ShieldCheck className="h-4 w-4" />
              {user?.is_active ? "Active" : "Disabled"}
            </dd>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
            <dt className="text-xs font-semibold text-slate-400 uppercase">
              Member Since
            </dt>
            <dd className="mt-1 text-sm text-slate-200">
              {user?.created_at ? new Date(user.created_at).toLocaleString() : "—"}
            </dd>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
            <dt className="text-xs font-semibold text-slate-400 uppercase">
              Session Expiration
            </dt>
            <dd className="mt-1 text-sm text-slate-200">
              {expiresAt ? new Date(expiresAt).toLocaleString() : "—"}
            </dd>
          </div>
        </dl>

        <div className="mt-6 flex justify-end border-t border-slate-800 pt-5">
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/15 px-5 py-2.5 text-sm font-semibold text-rose-200 hover:bg-rose-500/25"
          >
            <LogOut className="h-4 w-4" />
            Sign Out & Revoke Session
          </button>
        </div>
      </div>
    </div>
  );
}
