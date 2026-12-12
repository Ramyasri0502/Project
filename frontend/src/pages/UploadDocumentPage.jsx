import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileUp, Lock } from "lucide-react";
import { apiFetch } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";

export function UploadDocumentPage() {
  const navigate = useNavigate();
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a supported file to upload.");
      return;
    }

    setUploading(true);
    setError("");
    setSuccess("");

    try {
      const formData = new FormData();
      formData.append("file", file);
      const doc = await apiFetch("/api/documents/upload", {
        method: "POST",
        body: formData,
      });
      setSuccess(`Uploaded "${doc.original_filename}" into private storage.`);
      setFile(null);
      setTimeout(() => navigate("/dashboard/documents"), 900);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Upload Document</h1>
        <p className="mt-1 text-sm text-slate-400">
          Files are validated by extension, MIME type, and signature before
          being placed in private storage with a random object key.
        </p>
      </div>

      <AlertBanner type="error" message={error} onClose={() => setError("")} />
      <AlertBanner
        type="success"
        message={success}
        onClose={() => setSuccess("")}
      />

      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-xl"
      >
        <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-700 bg-slate-950/60 px-6 py-12 text-center transition hover:border-sky-500">
          <div className="rounded-2xl bg-sky-500/15 p-3 text-sky-400">
            <FileUp className="h-7 w-7" />
          </div>
          <p className="mt-4 text-sm font-semibold text-white">
            {file ? file.name : "Choose a document from your device"}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Supported: PDF, DOCX, XLSX, TXT, PNG, JPG, GIF, WEBP (max 10 MB)
          </p>
          <input
            type="file"
            accept=".pdf,.docx,.xlsx,.txt,.png,.jpg,.jpeg,.gif,.webp"
            className="sr-only"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
        </label>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Lock className="h-3.5 w-3.5 text-sky-400" />
            <span>Private by default — only you can access until shared</span>
          </div>
          <button
            type="submit"
            disabled={uploading || !file}
            className="rounded-xl bg-sky-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
          >
            {uploading ? "Uploading Securely..." : "Upload to Vault"}
          </button>
        </div>
      </form>
    </div>
  );
}
