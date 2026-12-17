/**
 * The one place the frontend talks to the backend. Pages call `api.get(...)`, `api.post(...)`
 * and so on, never `fetch` directly, so errors are handled the same way everywhere.
 *
 * Every request goes to a path under /api on the page's own origin. In development the
 * Vite dev server forwards it to FastAPI (see vite.config.ts); in production a reverse proxy does.
 * The API's rules, including its error format, are in docs/API.md.
 */

import type { ErrorResponse } from "@/lib/api-types"

/** A failed API call. Its `message` is safe to show to the user. */
export class ApiError extends Error {
  /** The HTTP status code, or 0 when no response arrived at all. */
  readonly status: number
  /** A stable reason to check in code, e.g. "document_not_found" (docs/API.md). */
  readonly code: string
  /** For validation errors (422): a message for each invalid field, by field name. */
  readonly fieldErrors: Record<string, string>

  constructor(message: string, status: number, code: string, fieldErrors: Record<string, string> = {}) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.code = code
    this.fieldErrors = fieldErrors
  }
}

type Method = "GET" | "POST" | "PATCH" | "DELETE"

async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" }
  if (body !== undefined) headers["Content-Type"] = "application/json"

  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      // Send cookies only to our own origin. The session cookie arrives in Phase 4.
      credentials: "same-origin",
    })
  } catch {
    // fetch rejects only when no HTTP response arrived: server down, network off, request blocked.
    // A response with an error status (404, 500...) does not reject; it is handled below.
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0, "network_error")
  }

  if (!response.ok) throw await toApiError(response)
  if (response.status === 204) return undefined as T // 204 No Content: success with no body
  return (await response.json()) as T
}

/**
 * Every error from our API has the same body: { code, detail, errors? } (docs/API.md).
 * A response from something else, such as the dev proxy when the backend is down, may have no JSON body at all.
 */
async function toApiError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as Partial<ErrorResponse>
    if (typeof body.code === "string" && typeof body.detail === "string") {
      const fieldErrors = Object.fromEntries((body.errors ?? []).map((error) => [error.field, error.message]))
      return new ApiError(body.detail, response.status, body.code, fieldErrors)
    }
  } catch {
    // The body wasn't JSON, or was empty: it didn't come from our API.
  }
  const message =
    response.status >= 500
      ? "The server had a problem. Try again in a moment. If it keeps happening, tell your Admin."
      : `The request failed (HTTP ${response.status}).`
  return new ApiError(message, response.status, "unknown_error")
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body),
  patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, body),
  delete: <T>(path: string) => request<T>("DELETE", path),
}
