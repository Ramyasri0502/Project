const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

let csrfToken = "";

export function setCsrfToken(token) {
  csrfToken = token || "";
}

export function getApiUrl(path) {
  return `${API_BASE}${path}`;
}

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

export async function apiFetch(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});

  const isFormData = options.body instanceof FormData;
  if (!isFormData && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && csrfToken) {
    headers.set("X-CSRF-Token", csrfToken);
  }

  const response = await fetch(getApiUrl(path), {
    ...options,
    method,
    headers,
    credentials: "include",
  });

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get("Content-Type") || "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const message =
      (isJson && payload?.detail) ||
      (typeof payload === "string" && payload) ||
      `Request failed (${response.status})`;
    throw new ApiError(message, response.status, payload);
  }

  return payload;
}

export async function fetchDocumentBlob(documentId, mode = "view") {
  const endpoint =
    mode === "download"
      ? `/api/documents/${documentId}/download`
      : `/api/documents/${documentId}/view`;

  const response = await fetch(getApiUrl(endpoint), {
    method: "GET",
    credentials: "include",
  });

  if (!response.ok) {
    let message = `Access denied (${response.status})`;
    try {
      const err = await response.json();
      if (err?.detail) message = err.detail;
    } catch {
      // keep fallback message
    }
    throw new ApiError(message, response.status);
  }

  const blob = await response.blob();
  return {
    blob,
    mimeType: response.headers.get("Content-Type") || blob.type,
  };
}
