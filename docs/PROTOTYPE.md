# Nexus AI – Prototype Review

**Status:** Approved · **Date:** 12 December 2026 · **Approved by:** project owner (GUGAN-VS)
**Prototype:** `prototype/` (ADR-012) · **Implements:** SRS v1.1

## 1. What the prototype is
A clickable React app with mock data only: no API calls, real sign-in or database. It shows every screen and screen state of the MVP so the design can be agreed on before any backend work. The real app is built separately in `frontend/` (Phase 3 and Phase 7) and reuses the prototype's components.

To run it:
```
cd prototype
npm install
npm run dev
```
Then open http://localhost:5173. Any email and password signs in; the demo panel decides the result.

## 2. Screens reviewed
| Screen | What it covers | SRS |
|---|---|---|
| Sign-in | Email and password; messages for a wrong password, a blocked sign-in and a deactivated account; "Forgot your password?" help | AUTH-01, AUTH-03, AUTH-09 |
| Choose a new password | Forced after signing in with a temporary password | AUTH-08 |
| App shell | Sidebar with Dashboard, Documents and Chat; Admin section for Admins; user menu with Your account and Sign out | AUTH-04 |
| Dashboard | Ask box, status counts, failed-processing alert, recent chats, documents shared with you; "Get started" for a new user | – |
| Documents | My documents, Shared with me, All documents (Admin); search and status filter; status badges with hints; failure reason and Retry | DOC-03, DOC-04, DOC-07, PRC-02, PRC-07, PRC-08 |
| Upload | File picker and drag and drop, several files at once, type and size checks against the Admin limit | DOC-01, DOC-02, DOC-06 |
| Share | Find active users, add and remove viewers, view-and-ask explanation | SHR-01 to SHR-05 |
| Delete document | Confirmation that lists exactly what is removed | DOC-05 |
| Chat | "Searching…" and "Writing…" progress, streamed answer, numbered citations, source panel, "not found" reply, document selection, Stop, error with Retry | CHT-01 to CHT-09 |
| Chat history | Newest first, rename, delete; "Source no longer available" for a deleted source | HIS-01 to HIS-06 |
| Users (Admin) | Create user with a temporary password, reset password, change role, deactivate and reactivate; blocked for yourself and the last Admin | ADM-01 to ADM-07 |
| Settings (Admin) | Upload limit from 1 to 50 MB for new uploads only; recent Admin activity; server information | ADM-08, SET-01, SET-02 |
| Your account | Profile and change password | AUTH-07 |
| Not found, no access | Pages for a wrong link and for a User opening an Admin page | – |

Every data screen has loading, empty, success and error states (USB-01, USB-02). The demo panel in `npm run dev` switches between them: role, sign-in result, new user (no data), slow loading and server error.

## 3. Decisions made in the review
| Decision | Affects |
|---|---|
| Passwords need at least 8 characters. | AUTH-10; used by AUTH-07, AUTH-08, ADM-01, ADM-05 |
| After 5 failed sign-in attempts in a row, sign-in is blocked for 15 minutes. | AUTH-09 |

Both are in the SRS since version 1.2 (AUTH-09, AUTH-10), and the backend enforces them from Phase 4.

## 4. Simplifications that the real app replaces
- All data is in memory and resets when the page reloads.
- Processing is simulated with timers. A file with "scan" in its name fails, as a scanned PDF would.
- Chat answers are scripted for a few topics (leave, notice period, laptops, Q3 sales). Every other question gets the "not found" reply.
- File type is checked by name only; the real server checks the content (DOC-02).
- Download shows a message instead of downloading.
- Retry after a server error always succeeds.

## 5. Known limits
- Built for desktop browsers; mobile layouts are out of scope for the MVP.
- Dark mode was not designed.
- Keyboard use and colour contrast were considered, but the prototype was not tested with a screen reader. This is checked in Phase 8.

## 6. After approval
The prototype is frozen (ADR-012). It changes only when a later decision changes the UI, and that change is recorded here.
