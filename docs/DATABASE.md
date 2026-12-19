# Nexus AI – Database Design

**Version:** 1.10 (approved) · **Date:** 19 December 2026 · **Implements:** SRS v1.1, Architecture v1.0

## 1. Entity diagram

```mermaid
erDiagram
  users ||--o{ sessions : "signs in with"
  users ||--o{ documents : owns
  users ||--o{ document_shares : "is given"
  documents ||--o{ document_shares : "shared through"
  documents ||--o{ document_chunks : "split into"
  documents ||--o{ processing_jobs : "processed by"
  users ||--o{ conversations : has
  conversations ||--o{ messages : contains
  messages ||--o{ message_citations : cites
  document_chunks |o--o{ message_citations : "cited by"
  conversations ||--o{ conversation_documents : "limited to"
  documents ||--o{ conversation_documents : "selected in"
  users |o--o{ audit_entries : performs
  users |o--o{ audit_entries : "is the subject of"

  users {
    uuid id PK
    text email UK "stored lowercase"
    text full_name
    text password_hash "Argon2id"
    text role "admin or user"
    bool is_active
    bool must_change_password
    int failed_login_count
    timestamptz locked_until "null when not locked"
    timestamptz last_login_at
    uuid created_by FK "null for the first admin"
    timestamptz created_at
    timestamptz updated_at
  }
  sessions {
    uuid id PK
    uuid user_id FK
    text token_hash UK "SHA-256 of the cookie token"
    timestamptz created_at
    timestamptz expires_at
  }
  documents {
    uuid id PK
    uuid owner_id FK
    text original_filename
    text content_type "application/pdf or text/plain"
    bigint size_bytes
    text storage_key UK "UUID file name on the volume"
    text status "uploaded, processing, ready, failed"
    text failure_reason
    timestamptz created_at
    timestamptz updated_at
    timestamptz processed_at
  }
  document_shares {
    uuid document_id PK, FK
    uuid user_id PK, FK
    uuid granted_by FK
    timestamptz created_at
  }
  document_chunks {
    uuid id PK
    uuid document_id FK
    int chunk_index "order within the document"
    int page_number "null for TXT"
    text content
    int token_count
    vector embedding "384 dimensions"
  }
  processing_jobs {
    uuid id PK
    uuid document_id FK
    text status "queued, running, succeeded, failed"
    int attempt "1 for the first run, 2 for the first retry"
    text error_message
    timestamptz created_at
    timestamptz started_at
    timestamptz finished_at
  }
  conversations {
    uuid id PK
    uuid user_id FK
    text title
    timestamptz created_at
    timestamptz updated_at
  }
  conversation_documents {
    uuid conversation_id PK, FK
    uuid document_id PK, FK
  }
  messages {
    uuid id PK
    uuid conversation_id FK
    text role "user or assistant"
    text content
    text status "complete, stopped, failed"
    text model_name "assistant messages only"
    timestamptz created_at
  }
  message_citations {
    uuid id PK
    uuid message_id FK
    int citation_number "the label shown, e.g. 1, 2"
    uuid document_id FK "set to null if the document is deleted"
    uuid chunk_id FK "set to null if the document is deleted"
    text document_name "copy kept for history"
    int page_number
    real similarity
  }
  app_settings {
    smallint id PK "always 1"
    int max_upload_mb "default 20, allowed 1 to 50"
    uuid updated_by FK "the Admin who last changed it"
    timestamptz updated_at
  }
  audit_entries {
    bigint id PK
    uuid actor_id FK "null for the setup command"
    text action "e.g. user.deactivated"
    uuid target_user_id FK "null if not about an account"
    jsonb details "e.g. a role change's from and to"
    timestamptz created_at
  }
```

`conversation_documents` supports CHT-08 (Should). Its migration is added when that feature is built.

`audit_entries` is the audit log (ADM-08, migration 0004):
- Rows are only added. The app never changes or deletes an entry.
- An entry points to the account it's about through `target_user_id`, a real foreign key. A type column plus an ID that could point to any table would be more general, but no foreign key can check it. A settings change (SET-01) has no target.
- `action` has no CHECK constraint, unlike other fixed value lists: each feature adds actions, and the `AuditAction` type in the code lists them.

`app_settings` holds the settings Admins change (SET-01, migration 0005), in at most one row (CHECK `id = 1`). The row is created the first time an Admin changes a setting; until then, the defaults in the code apply (20 MB). So migrations hold no data, and an empty table can't break the app.

## 2. Conventions
- Table names are plural snake_case. Timestamps are `timestamptz`, stored in UTC.
- Fixed value lists (role, status) are `text` columns with a CHECK constraint, not PostgreSQL enum types, which are awkward to change with Alembic.
- Primary keys are UUIDs (ADR-007), except `audit_entries` (append-only, never used in URLs) and `app_settings` (a single row).
- There is no separate table for a document's full text: the chunks hold all extracted text.

## 3. Deleting
- Users are never deleted (ADM-07), so foreign keys to `users` use RESTRICT.
- Deleting a document removes its chunks, shares, jobs and conversation selections (CASCADE). Its citations stay, with `document_id` and `chunk_id` set to null (HIS-04). The API then deletes the file from the volume (DOC-05).
- Deleting a conversation removes its messages and their citations (CASCADE).
- Deactivating a user deletes all of their sessions (AUTH-03).

## 4. Access is checked when data is read
- Revoking a share deletes its `document_shares` row. Old citations remain; when one is opened, the API checks access and shows "Source no longer available" (HIS-04).
- `conversation_documents` only narrows a search. It never grants access: retrieval always applies the access filter as well.

## 5. Processing jobs
- The worker claims the oldest queued job with `SELECT … FOR UPDATE SKIP LOCKED` (ADR-005).
- A retry inserts a new job with the next `attempt` number, so the history is kept.
- When the worker starts, any job still marked running is set to failed, and its document to Failed with "Processing was interrupted. Retry it." (PRC-09). This assumes a single worker.
- A retry (PRC-08) locks the document's row while it checks that the document is Failed, so two retries at once can't both queue a job.

## 6. Constraints and indexes
| Table | Constraints and indexes |
|---|---|
| users | Unique `email`; CHECK `email = lower(email)`, so the same address can't be stored twice in different cases; CHECK on `role`. |
| sessions | Unique `token_hash`; index on `user_id`. |
| documents | Index on `owner_id`; unique `storage_key`; CHECK on `content_type` and `status` (migration 0006). |
| document_shares | Primary key (`document_id`, `user_id`); index on `user_id` (for "Shared with me"); migration 0007. |
| document_chunks | Unique (`document_id`, `chunk_index`). Its index starts with `document_id`, so it also finds a document's chunks: no separate index. CHECK `chunk_index >= 0`, `page_number >= 1` (or null), `token_count > 0`. Migration 0009. The `embedding` column (`vector(384)`, NOT NULL) came with migration 0010, which also deleted the chunks saved without one and queued their documents again, as a new attempt. No vector index yet (ADR-003). |
| processing_jobs | Partial unique index on `document_id` where status is queued or running, so a document never has two active jobs. Partial index on `created_at` where status is queued, for claiming jobs. Migration 0008, which also queues a job for every document uploaded before it. |
| conversations | Index on (`user_id`, `updated_at`). |
| messages | Index on (`conversation_id`, `created_at`). |
| message_citations | Unique (`message_id`, `citation_number`). |
| app_settings | CHECK `id = 1`; CHECK `max_upload_mb` between 1 and 50 (SET-01). |

## 7. The search query (SEC-02)
The permission filter and the similarity search run as one query (`app/modules/chat/retrieval.py`):

```sql
SELECT c.id, c.document_id, d.original_filename, c.page_number, c.content,
       1 - (c.embedding <=> :question_embedding) AS similarity
FROM document_chunks c
JOIN documents d ON d.id = c.document_id
WHERE d.status = 'ready'
  AND (d.owner_id = :user_id
       OR d.id IN (SELECT s.document_id FROM document_shares s
                   WHERE s.user_id = :user_id))
ORDER BY c.embedding <=> :question_embedding, c.document_id, c.chunk_index
LIMIT 5;
```

`<=>` is pgvector's cosine distance operator. The access condition is the one the document list uses (`in_library_of` in `app/modules/documents/service.py`), so search and the library can't disagree. Filtering inside the query also means another user's chunks never take any of the 5 places, however similar they are. An Admin's selected documents (section 4 of the SRS) add `OR d.id = ANY(:selected_ids)` to the access condition.