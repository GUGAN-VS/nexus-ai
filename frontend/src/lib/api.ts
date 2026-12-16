/**
 * The one place the frontend talks to the backend. Pages call `api.get(...)`, `api.post(...)`
 * and so on, never `fetch` directly, so errors are handled the same way everywhere.
 *
 * Every request goes to a path under /api on the page's own origin. In development the
 * Vite dev server forwards it to FastAPI (see vite.config.ts); in production a reverse proxy does.
 */

/** A failed API call. `status` is the HTTP status code, or 0 when no response arrived at all. */
export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = "ApiError"
    this.status = status
  }
}

type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE"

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
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0)
  }

  if (!response.ok) throw new ApiError(await errorMessage(response), response.status)
  if (response.status === 204) return undefined as T // 204 No Content: success with no body
  return (await response.json()) as T
}

/**
 * A message a person can act on. FastAPI puts the reason in `detail`: a string for errors
 * the backend raises on purpose, a list for request validation errors (422).
 */
async function errorMessage(response: Response): Promise<string> {
  try {
    const data: unknown = await response.json()
    if (data && typeof data === "object" && "detail" in data && typeof data.detail === "string") {
      return data.detail
    }
  } catch {
    // The body wasn't JSON, or was empty. Fall back to a message based on the status.
  }
  if (response.status >= 500) {
    return "The server had a problem. Try again in a moment. If it keeps happening, tell your Admin."
  }
  return `The request failed (HTTP ${response.status}).`
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body),
  patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, body),
  delete: <T>(path: string) => request<T>("DELETE", path),
}
