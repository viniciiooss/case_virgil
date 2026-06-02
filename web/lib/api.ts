export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/**
 * Carries the HTTP status (0 = the request never reached the server: offline,
 * DNS, CORS, timeout) so callers can tell "wrong password" (401/403) apart from
 * "API is down" and show the right message.
 */
export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function api(path: string, init?: RequestInit) {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      headers: { "content-type": "application/json", ...(init?.headers || {}) },
      cache: "no-store",
      ...init,
    });
  } catch {
    // Network-level failure: server unreachable, offline, CORS, or aborted.
    throw new ApiError("Não foi possível alcançar a API.", 0);
  }
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new ApiError(detail.detail || `HTTP ${res.status}`, res.status);
  }
  return res.json();
}

// Dashboard endpoints carry the shared password as a query param.
export const dash = (path: string, password: string, init?: RequestInit) =>
  api(`${path}${path.includes("?") ? "&" : "?"}password=${encodeURIComponent(password)}`, init);
