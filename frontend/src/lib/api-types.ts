/**
 * The shapes of the JSON the API sends and receives.
 *
 * Each type mirrors a Pydantic schema in backend/app. When a schema changes there,
 * change it here too. TypeScript can't check data that arrives over the network,
 * so these types are a promise about the API, not a guarantee.
 */

/** The body of every error response (backend/app/core/errors.py, docs/API.md) */
export type ErrorResponse = {
  code: string
  detail: string
  errors?: { field: string; message: string }[]
}

/** GET /api/health (backend/app/core/health.py) */
export type HealthResponse = {
  status: "ok"
}

/** Processing state of an uploaded document (SRS DOC-05). The documents API arrives in Phase 4. */
export type DocStatus = "uploaded" | "processing" | "ready" | "failed"
