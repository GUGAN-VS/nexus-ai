# Nexus AI – API conventions

**Version:** 1.10 · **Date:** 19 December 2026 · **Decision record:** ADR-013 in [ARCHITECTURE.md](ARCHITECTURE.md)

The rules every endpoint follows. The endpoints themselves are listed in the interactive API docs at http://localhost:8000/api/docs, generated from the code.

## 1. Addresses
- Everything is under `/api`, with no version number (`/api/v1`). The frontend and the API are built, tested and deployed together, so there is never an older frontend to keep working.
- Collections are plural nouns, in lowercase, with hyphens between words: `/api/documents`, `/api/documents/{document_id}/shares`.
- One item is its collection plus its ID: `/api/documents/{document_id}`. IDs are UUIDs (ADR-007).
- Addresses never end with a slash.
- An action that isn't create, read, update or delete is a verb after the item, called with POST: `POST /api/documents/{document_id}/retry`, `POST /api/auth/sign-in`.
- Admin-only endpoints are under `/api/admin/`, for example `/api/admin/users`. One check on that prefix protects them all, and they're easy to spot in reviews and tests. Endpoints that other users can call never go there.

## 2. Methods and success responses
| Method | Used for | Success response |
|---|---|---|
| GET | Reading. It never changes anything. | 200 with the data |
| POST | Creating an item | 201 with the new item |
| POST | An action (`…/retry`, `…/sign-in`) | 200 with the result, or 204 with no body |
| PATCH | Changing some fields of an item | 200 with the updated item |
| DELETE | Deleting an item | 204 with no body |

PUT isn't used: every update is a PATCH that sends only the fields that change.

## 3. JSON
- Field names use `snake_case`, as in Python and the database: `created_at`, `owner_id`. The frontend uses the same names, so nothing translates between the two.
- IDs are UUID strings.
- Dates and times are ISO 8601 in UTC: `"2026-12-17T09:30:00Z"`. The frontend shows them in the user's local time.
- Values from a fixed set, such as a status or a role, are lowercase strings: `"ready"`, `"admin"`.
- A value that isn't set is `null`. A list is never `null`: an empty list is `[]`.
- Sizes are in bytes; the frontend formats them.
- A list is wrapped in an object, `{"items": [...]}`, so fields such as a total can be added later without breaking the frontend. There is no paging in the MVP: the SRS expects up to 10 users, and documents in the hundreds.

Streamed answers (ADR-008) are the one exception: `text/event-stream` instead of JSON. Errors found before the stream starts use the normal error format. An error during the stream is sent as an `error` event, with the same `code` and `detail`.

## 4. Errors
Every error response has the same body, whether the error comes from our code or from FastAPI:
```json
{"code": "document_not_found", "detail": "This document doesn't exist, or it isn't shared with you."}
```
- **`code`** is a stable reason in `snake_case`, for code to check. For example, the sign-in form tells a wrong password apart from a blocked account this way. Once a code is in use, it doesn't change.
- **`detail`** is one or two sentences for a person: what went wrong and what to do next (USB-02). The frontend can show it as it is. It never contains tracebacks, SQL, file paths or other users' data.
- **`errors`** is only present on validation errors (422), with one entry per invalid field: `{"field": "email", "message": "..."}`. Nested fields are joined with dots, such as `items.0.name`. Error responses never repeat the submitted values, so a password is never sent back.

| Status | Default code | When |
|---|---|---|
| 400 | `bad_request` | The request can't be processed, e.g. a PDF that can't be read. |
| 401 | `not_authenticated` | No session, or the session ended (expired, signed out, account deactivated: AUTH-03, AUTH-05). The frontend goes to the sign-in page. |
| 403 | `permission_denied` | Signed in, but the role isn't allowed, e.g. a User calling `/api/admin/…`. |
| 404 | `not_found` | The item doesn't exist, **or** the user isn't allowed to know it exists. A document the user can't access always returns 404, never 403 (SEC-03). |
| 409 | `conflict` | The request clashes with the current state, e.g. an email address that's already used, or demoting the last Admin (ADM-06). |
| 413 | `file_too_large` | An upload over the Admin's size limit (DOC-02, SET-01). |
| 415 | `unsupported_file_type` | An upload that isn't a PDF or TXT file, judged by its content (DOC-02). |
| 422 | `validation_error` | The request body, query or path doesn't pass validation. |
| 429 | `too_many_attempts` | Sign-in is blocked after 5 failed attempts in a row (AUTH-09). The `Retry-After` header gives the seconds to wait. |
| 500 | `internal_error` | Anything unexpected. The details go to the server log only. |
| 503 | `service_unavailable` | Something the API depends on isn't running, e.g. Ollama. |

A feature uses a more specific code where the frontend needs to tell cases apart, such as `invalid_credentials`, `email_taken` or `last_admin`. Each feature defines its own codes.

**In the backend** (`app/core/errors.py`):
- Report an error by raising an `AppError` subclass, from a route or a service: `raise NotFoundError("This document doesn't exist, or it isn't shared with you.", code="document_not_found")`. Don't raise FastAPI's `HTTPException`.
- The table's 401, 403, 404, 409, 413, 415, 429 and 503 have classes already. The others are added with the feature that first needs them.
- List the errors a route can return, so they appear in the API docs: `responses=error_responses(404, 409)`. Routes that take input also list 422. The docs then show our format instead of FastAPI's default.
- Unexpected exceptions become a 500 response automatically, and Uvicorn logs the traceback.

**In the frontend** (`src/lib/api.ts`):
- `api.get(...)` and the other functions throw an `ApiError` with `status`, `code`, `message` (the `detail`) and `fieldErrors`.
- Show `message` to the user. Check `code` in code, never the message text.
- `code` is `network_error` (with `status` 0) when no response arrived. It's `unknown_error` when the response didn't come from our API, such as the dev proxy's 500 when the backend is stopped.

## 5. Validation
- The frontend checks input as the user types, for instant feedback (`src/lib/validation.ts`).
- The backend checks everything again with Pydantic, because only the server can be trusted (SEC-02). When the two disagree, the backend's rules are the real ones.

## 6. Sign-in and permissions
- The session travels in an HttpOnly cookie (ADR-004), which the browser sends automatically to the same origin. Tokens never appear in JavaScript, URLs or logs.
- `POST /api/auth/sign-in` sets the cookie `nexus_session`: HttpOnly, SameSite=Strict, limited to `/api`, and kept for as long as the session lasts (`SESSION_HOURS`, 8 by default: AUTH-05). `POST /api/auth/sign-out` removes it. `GET /api/auth/me` returns the signed-in user; the frontend calls it when it starts.
- Sign-in errors: 401 `invalid_credentials` for a wrong email or password (the same answer for both, so nobody can find out which emails have accounts), 403 `account_deactivated` only when the password is right, and 429 `too_many_attempts` after 5 failed attempts in a row (AUTH-09).
- `POST /api/auth/change-password` takes the current and the new password (AUTH-07). A wrong current password is a 400 `wrong_password`, not a 401, because the user is still signed in; it counts towards the same lockout as sign-in. The change signs the user out of their other sessions.
- After signing in with a temporary password (`must_change_password` is true), every endpoint answers 403 `password_change_required`, except `/api/auth/me`, `/api/auth/change-password` and `/api/auth/sign-out` (AUTH-08).
- Every endpoint except sign-in and the health check needs a signed-in user.
- The Admin's user management is under `/api/admin/users` (ADM-01 to ADM-07): `GET` lists every account, active or not; `POST` creates one; `PATCH /{user_id}` changes `role` or `is_active`; `POST /{user_id}/reset-password` sets a new temporary password.
- Temporary passwords (ADM-01, ADM-05) are made up in the browser and sent with the request. The Admin gives them to the person privately, who must replace them at the next sign-in. No response ever contains a password.
- Deactivating a user or resetting their password signs them out at once. A reset also lifts a sign-in block (AUTH-09).
- Admins can't change their own role, deactivate themselves or reset their own password there: 409 `own_account`. The last active Admin can't be demoted or deactivated: 409 `last_admin` (ADM-06).
- `GET /api/admin/audit-entries` returns the latest 100 Admin actions, newest first (ADM-08). Each entry has `actor` and `target` (`{id, full_name}`, or `null`), an `action` such as `user.deactivated`, and `details`, such as `{"from": "user", "to": "admin"}` for a role change. An entry with no `actor` was made by the setup command. Only real changes are recorded: a request that sends the current values, or is refused, adds nothing.
- `GET /api/settings` returns the settings every signed-in user needs, such as `{"max_upload_mb": 20}` for the upload dialog. Admins change them with `PATCH /api/admin/settings` (SET-01): the limit is a whole number of MB from 1 to 50, it applies to new uploads only (SET-02), and each change goes in the audit log as `settings.changed`.
- Permission checks happen in the service layer, so the API, the worker and other modules all get the same checks (SEC-02).

## 7. Documents
- `POST /api/documents?filename=report.pdf` uploads one file. The request body is the file itself, not a form (ADR-014): `fetch(url, {method: "POST", body: file})`. It returns the new document (201), with status `uploaded`. The worker then processes it in the background (PRC-01): the status becomes `processing`, then `ready`, or `failed` with a `failure_reason` the owner can act on (PRC-02, PRC-08). The frontend checks the status again to follow along.
- The server checks the file by its content, not just its name (DOC-02): a `.pdf` must really be a PDF, and a `.txt` must be UTF-8 text. Errors: 415 `unsupported_file_type`, 413 `file_too_large` (over the limit from `GET /api/settings`), 400 `empty_file`, and 422 for a missing or invalid `filename`. The `detail` says what to do.
- `GET /api/documents` is the user's library, newest first. Each document includes its `owner` (`{id, full_name}`), so the frontend can split the list into My documents and Shared with me (DOC-03).
- `GET` and `DELETE /api/documents/{document_id}`: a document the user can't access gives 404 `document_not_found`, exactly like one that doesn't exist (SEC-03). Only the owner or an Admin can delete a document, and deleting it removes its file too (DOC-05).
- `GET /api/admin/documents` lists every user's documents (DOC-04).
- `POST /api/documents/{document_id}/retry` processes a failed document again (PRC-08). It returns the document (200), back to status `uploaded`, and a new job, the next attempt, waits for the worker. Only the owner or an Admin can retry: someone the document is shared with gets 403 `permission_denied`. A document that isn't `failed` gives 409 `document_not_failed`.
- A document the worker was processing when it stopped (a crash, a forced stop) is marked `failed` when the worker starts again, with the reason "Processing was interrupted. Retry it." (PRC-09).
- `GET /api/documents/{document_id}/shares` lists who has access, by name (SHR-03). `POST` to the same address with `{"user_ids": [...]}` gives one or more active users read-only access, and returns everyone who has it now (200); people who already have access, including the owner, are skipped. `DELETE /api/documents/{document_id}/shares/{user_id}` revokes one person's access, from their next request on.
- Only the owner or an Admin manages access (SHR-04). Someone the document is shared with gets 403 `permission_denied` there, and when deleting it, because they can see it (SHR-02). Anyone else gets 404 `document_not_found`. Sharing with a deactivated or unknown user is a 409 `user_unavailable`; revoking access nobody has is a 404 `share_not_found`.
- `GET /api/users` lists the active users, by name, with `id`, `full_name` and `email`: the people a document can be shared with (SHR-05). Every signed-in user can read it.

## 8. Chat
- `POST /api/chat/ask` with `{"question": "..."}` answers a question from the documents in the user's library (CHT-01 to CHT-03). It returns `{"answer": "...", "passages": [...]}`. Each passage has the `number` the answer cites, as in [1], and `document_id`, `document_name`, `page_number` (null for TXT), `content` and `similarity`.
- When nothing in the library is relevant enough, `answer` is "I couldn't find this in your documents." and `passages` is empty (CHT-06, ADR-015).
- A question has 1 to 1,000 characters, not counting spaces at either end. An answer takes 15 to 30 seconds, and about 20 more for the first question after the API starts. When Ollama isn't running, the response is 503 `service_unavailable`.
- This endpoint is temporary. Answers will stream as they're written (CHT-04, ADR-008) and belong to saved conversations (HIS-01), whose endpoints replace it later in Phase 6.
