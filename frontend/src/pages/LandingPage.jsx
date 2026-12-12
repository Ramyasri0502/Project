import { Link } from "react-router-dom";
import {
  ArrowRight,
  FileLock2,
  KeyRound,
  Link2Off,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const features = [
  {
    icon: FileLock2,
    title: "Private Backend-Streamed Storage",
    description:
      "Documents live in a private storage bucket with zero public URLs. Every view and download streams through FastAPI after real-time authorization.",
  },
  {
    icon: KeyRound,
    title: "Strict Server-Side RBAC & Shares",
    description:
      "Explicit VIEW and DOWNLOAD permissions enforced per request in PostgreSQL—never relying on client buttons or signed links.",
  },
  {
    icon: Link2Off,
    title: "Immediate Access Revocation",
    description:
      "Revoking a share updates PostgreSQL immediately and blocks every subsequent view, download, or API request on that document ID.",
  },
  {
    icon: Terminal,
    title: "Tamper-Evident Audit Chain",
    description:
      "Every security-relevant action is linked in a SHA-256 hash chain protected by PostgreSQL append-only triggers.",
  },
];

export function LandingPage() {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-600 text-white shadow-lg shadow-sky-600/30">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <span className="text-lg font-bold tracking-tight text-white">
              TrustVault
            </span>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
              >
                Go to Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg px-4 py-2 text-sm font-medium text-slate-300 hover:text-white"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
                >
                  Create Account
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-24">
        <div className="mx-auto max-w-3xl text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-sky-500/30 bg-sky-500/10 px-3.5 py-1 text-xs font-semibold text-sky-300">
            <ShieldCheck className="h-3.5 w-3.5" />
            Zero-Trust Document Sharing & Tamper-Evident Auditing
          </span>
          <h1 className="mt-6 text-4xl font-extrabold tracking-tight text-white sm:text-5xl">
            Share sensitive documents without losing control.
          </h1>
          <p className="mt-5 text-lg leading-relaxed text-slate-300">
            TrustVault protects confidential files with HTTP-only server-side
            sessions, per-request PostgreSQL authorization, private object
            storage, immediate revocation, and a SHA-256 hash-chained audit
            trail.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <Link
              to={user ? "/dashboard" : "/register"}
              className="inline-flex items-center gap-2 rounded-xl bg-sky-600 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-sky-600/25 hover:bg-sky-500"
            >
              {user ? "Open Vault Dashboard" : "Get Started Securely"}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/login"
              className="rounded-xl border border-slate-700 bg-slate-900 px-6 py-3 text-sm font-semibold text-slate-200 hover:bg-slate-800"
            >
              Sign In to Existing Account
            </Link>
          </div>
        </div>

        <section className="mt-20 grid gap-6 sm:grid-cols-2">
          {features.map((f) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 transition hover:border-sky-500/40"
              >
                <div className="inline-flex rounded-xl bg-sky-500/15 p-2.5 text-sky-400">
                  <Icon className="h-5 w-5" />
                </div>
                <h2 className="mt-4 text-lg font-semibold text-white">
                  {f.title}
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-400">
                  {f.description}
                </p>
              </div>
            );
          })}
        </section>
      </main>
    </div>
  );
}
