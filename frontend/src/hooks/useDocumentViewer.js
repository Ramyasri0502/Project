import { useCallback, useEffect, useState } from "react";
import { fetchDocumentBlob } from "../api/client";

export function useDocumentViewer() {
  const [previewDoc, setPreviewDoc] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [textContent, setTextContent] = useState("");
  const [mimeType, setMimeType] = useState("");
  const [canDownload, setCanDownload] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const closePreview = useCallback(() => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewDoc(null);
    setPreviewUrl("");
    setTextContent("");
    setMimeType("");
  }, [previewUrl]);

  const openView = useCallback(async (doc, allowDownload) => {
    setBusyId(doc.id || doc.document_id);
    setError("");
    try {
      const docId = doc.document_id || doc.id;
      const { blob, mimeType: serverMime } = await fetchDocumentBlob(docId, "view");
      if (previewUrl) URL.revokeObjectURL(previewUrl);

      if (serverMime.startsWith("text/plain")) {
        setTextContent(await blob.text());
        setPreviewUrl("");
      } else {
        setTextContent("");
        setPreviewUrl(URL.createObjectURL(blob));
      }
      setMimeType(serverMime);
      setCanDownload(Boolean(allowDownload));
      setPreviewDoc({ ...doc, id: docId });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }, [previewUrl]);

  const triggerDownload = useCallback(async (doc) => {
    const docId = doc.document_id || doc.id;
    setBusyId(docId);
    setError("");
    try {
      const { blob } = await fetchDocumentBlob(docId, "download");
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = doc.original_filename || "document";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }, []);

  return {
    previewDoc,
    previewUrl,
    textContent,
    mimeType,
    canDownload,
    busyId,
    error,
    setError,
    openView,
    triggerDownload,
    closePreview,
  };
}
