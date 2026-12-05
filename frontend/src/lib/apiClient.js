import { getCsrfToken } from "./csrf";

const CLINIC_STORAGE_KEY = "clinic_id";

export class ApiError extends Error {
  constructor(message, { status, data } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

let clinicId = sessionStorage.getItem(CLINIC_STORAGE_KEY) || null;
let onUnauthorized = null;

export function setClinicId(id) {
  clinicId = id || null;
  if (clinicId) sessionStorage.setItem(CLINIC_STORAGE_KEY, clinicId);
  else sessionStorage.removeItem(CLINIC_STORAGE_KEY);
}

export function getClinicId() {
  return clinicId;
}

export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

async function ensureCsrf() {
  if (!getCsrfToken()) {
    await fetch("/api/auth/csrf/", { credentials: "include" });
  }
}

function buildUrl(path, params) {
  const url = path.startsWith("http") ? new URL(path) : new URL(path, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
    });
  }
  return url.pathname + url.search;
}

export async function apiClient(path, options = {}) {
  const {
    method = "GET",
    body,
    params,
    headers = {},
    skipClinic = false,
    signal,
  } = options;

  const upper = method.toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(upper)) {
    await ensureCsrf();
  }

  const reqHeaders = {
    Accept: "application/json",
    ...headers,
  };

  if (body !== undefined && !(body instanceof FormData)) {
    reqHeaders["Content-Type"] = "application/json";
  }

  const csrf = getCsrfToken();
  if (csrf) reqHeaders["X-CSRFToken"] = csrf;

  if (!skipClinic && clinicId) {
    reqHeaders["X-Clinic-ID"] = clinicId;
  }

  const res = await fetch(buildUrl(path, params), {
    method: upper,
    credentials: "include",
    headers: reqHeaders,
    body:
      body === undefined
        ? undefined
        : body instanceof FormData
          ? body
          : JSON.stringify(body),
    signal,
  });

  if (res.status === 204) return null;

  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await res.json().catch(() => null)
    : await res.text();

  if (res.status === 401) {
    onUnauthorized?.();
    throw new ApiError("Unauthorized", { status: 401, data });
  }

  if (!res.ok) {
    const detail =
      (data && (data.detail || data.message)) ||
      (typeof data === "string" ? data : null) ||
      `Request failed (${res.status})`;
    throw new ApiError(
      typeof detail === "string" ? detail : JSON.stringify(detail),
      { status: res.status, data },
    );
  }

  return data;
}

export const api = {
  get: (path, opts) => apiClient(path, { ...opts, method: "GET" }),
  post: (path, body, opts) => apiClient(path, { ...opts, method: "POST", body }),
  put: (path, body, opts) => apiClient(path, { ...opts, method: "PUT", body }),
  patch: (path, body, opts) => apiClient(path, { ...opts, method: "PATCH", body }),
  delete: (path, opts) => apiClient(path, { ...opts, method: "DELETE" }),
};
