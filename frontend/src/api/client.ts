/** The single API layer. Every network call in the app goes through here (same origin, /api). */

import { NAME } from "@/brand";

const TOKEN_KEY = "rm_token";

export interface ErrorEnvelope {
  code?: string;
  message?: string;
  hint?: string;
  retryable?: boolean;
  request_id?: string;
  detail?: string | { msg?: string }[];
}

export class ApiError extends Error {
  status: number;
  code: string;
  hint: string;
  retryable: boolean;
  requestId: string;

  constructor(
    status: number,
    message: string,
    opts: { code?: string; hint?: string; retryable?: boolean; requestId?: string } = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = opts.code ?? `HTTP_${status}`;
    this.hint = opts.hint ?? "";
    this.retryable = opts.retryable ?? false;
    this.requestId = opts.requestId ?? "";
  }
}

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable: the session simply will not survive a reload */
  }
}

export const UNAUTHORIZED_EVENT = "rm:unauthorized";

export function friendlyErrorMessage(err: ApiError): string {
  switch (err.code) {
    case "PRIVACY_BLOCKED":
      return `${err.message} Open Settings to enable cloud access or disable local-only on this project.`;
    case "LLM_AUTH_ERROR":
      return `${err.message} Open Settings to update or test your API key.`;
    case "EXTRA_MISSING":
      return `${err.message} Install optional extras from backend/requirements-extras.txt.`;
    case "ILLEGAL_TRANSITION":
    case "CHECKPOINT_REQUIRED":
      return err.hint ? `${err.message} ${err.hint}` : err.message;
    default:
      return err.hint ? `${err.message} ${err.hint}` : err.message;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as ErrorEnvelope;
    if (typeof body?.message === "string" && body.message) {
      return new ApiError(res.status, body.message, {
        code: body.code,
        hint: body.hint,
        retryable: body.retryable,
        requestId: body.request_id,
      });
    }
    if (typeof body?.detail === "string") {
      return new ApiError(res.status, body.detail, { code: body.code, hint: body.hint, requestId: body.request_id });
    }
    if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
      return new ApiError(res.status, String(body.detail[0].msg), { code: "VALIDATION_ERROR" });
    }
  } catch {
    /* not JSON */
  }
  return new ApiError(res.status, `Request failed (${res.status})`);
}

async function raw(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<Response> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { method, headers, body: payload, signal });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(0, `Cannot reach the ${NAME} server. Is it still running?`, {
      code: "NETWORK_OFFLINE",
      hint: "Check that the backend is running on localhost:8000 and try again.",
      retryable: true,
    });
  }
  if (res.status === 401 && token && !path.startsWith("/auth/")) {
    setToken(null);
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }
  if (!res.ok) throw await parseError(res);
  return res;
}

async function json<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const res = await raw(method, path, body, signal);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal) => json<T>("GET", path, undefined, signal),
  post: <T>(path: string, body?: unknown) => json<T>("POST", path, body ?? {}),
  put: <T>(path: string, body?: unknown) => json<T>("PUT", path, body ?? {}),
  patch: <T>(path: string, body?: unknown) => json<T>("PATCH", path, body ?? {}),
  del: <T = void>(path: string, body?: unknown) => json<T>("DELETE", path, body),
  upload: <T>(path: string, form: FormData) => json<T>("POST", path, form),
  async download(path: string, filename: string, method: "GET" | "POST" = "GET"): Promise<void> {
    const res = await raw(method, path, method === "POST" ? {} : undefined);
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  },
  async openPaperFile(paperId: number, page?: number): Promise<void> {
    const { url } = await json<{ url: string; expires_in: number }>("POST", `/papers/${paperId}/signed-url`, {});
    window.open(`${url}${page ? `#page=${page}` : ""}`, "_blank", "noopener,noreferrer");
  },
};
