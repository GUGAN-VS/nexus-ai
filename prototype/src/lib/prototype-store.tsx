import { createContext, useContext, useState } from "react"
import type { ReactNode } from "react"
import { CURRENT_USER_ID, SCANNED_PDF_REASON, seedAudit, seedDocs, seedUsers } from "@/mocks/data"
import type { AuditEntry, Doc, Role, User } from "@/mocks/data"
import { newId } from "@/lib/format"

// In-memory state for the prototype. It resets when the page reloads
// (only the sign-in state is kept, in sessionStorage, so a reload doesn't sign you out).

export type SignInResult = "success" | "first-sign-in" | "wrong-password" | "locked" | "deactivated"

export type DemoSettings = {
  role: Role
  signInResult: SignInResult
  emptyData: boolean
  slowLoading: boolean
  serverError: boolean
}

export type Session = "signed-out" | "change-password" | "signed-in"

type Store = {
  demo: DemoSettings
  setDemo: (patch: Partial<DemoSettings>) => void
  session: Session
  setSession: (session: Session) => void
  /** The signed-in user, with the demo role applied */
  me: User
  users: User[]
  docs: Doc[]
  maxUploadMb: number
  audit: AuditEntry[]
  uploadDocs: (files: { name: string; sizeBytes: number }[]) => void
  retryDoc: (id: string) => void
  deleteDoc: (id: string) => void
  setSharing: (docId: string, userIds: string[]) => void
  createUser: (user: Pick<User, "name" | "email" | "role">) => void
  updateUser: (id: string, patch: Partial<Pick<User, "role" | "active">>) => void
  setMaxUploadMb: (mb: number) => void
  logAction: (action: string) => void
}

const StoreContext = createContext<Store | null>(null)
const SESSION_KEY = "nexus-prototype-session"

function readSession(): Session {
  const saved = sessionStorage.getItem(SESSION_KEY)
  return saved === "signed-in" || saved === "change-password" ? saved : "signed-out"
}

export function PrototypeProvider({ children }: { children: ReactNode }) {
  const [demo, setDemoState] = useState<DemoSettings>({
    role: "admin",
    signInResult: "success",
    emptyData: false,
    slowLoading: false,
    serverError: false,
  })
  const [session, setSessionState] = useState<Session>(readSession)
  const [users, setUsers] = useState<User[]>(seedUsers)
  const [allDocs, setAllDocs] = useState<Doc[]>(seedDocs)
  const [maxUploadMb, setMaxUploadMbState] = useState(20)
  const [audit, setAudit] = useState<AuditEntry[]>(seedAudit)

  const baseMe = users.find((u) => u.id === CURRENT_USER_ID) ?? seedUsers[0]
  const me: User = { ...baseMe, role: demo.role }
  const docs = demo.emptyData ? allDocs.filter((d) => d.addedInSession) : allDocs

  const logAction = (action: string) =>
    setAudit((entries) => [{ id: newId(), at: "Just now", actor: me.name, action }, ...entries])

  const patchDoc = (id: string, patch: Partial<Doc>) =>
    setAllDocs((ds) => ds.map((d) => (d.id === id ? { ...d, ...patch } : d)))

  // Simulates the worker: Uploaded -> Processing -> Ready (or Failed for files with "scan" in the name)
  const simulateProcessing = (id: string, name: string) => {
    window.setTimeout(() => patchDoc(id, { status: "processing", failureReason: undefined }), 1500)
    window.setTimeout(() => {
      if (/scan/i.test(name)) patchDoc(id, { status: "failed", failureReason: SCANNED_PDF_REASON })
      else patchDoc(id, { status: "ready" })
    }, 6000)
  }

  const store: Store = {
    demo,
    setDemo: (patch) => setDemoState((d) => ({ ...d, ...patch })),
    session,
    setSession: (next) => {
      sessionStorage.setItem(SESSION_KEY, next)
      setSessionState(next)
    },
    me,
    users,
    docs,
    maxUploadMb,
    audit,
    uploadDocs: (files) => {
      const added: Doc[] = files.map((f) => ({
        id: newId(),
        name: f.name,
        sizeBytes: f.sizeBytes,
        ownerId: me.id,
        uploadedAt: "Just now",
        status: "uploaded",
        sharedWith: [],
        addedInSession: true,
      }))
      setAllDocs((ds) => [...added, ...ds])
      added.forEach((d) => simulateProcessing(d.id, d.name))
    },
    retryDoc: (id) => {
      const doc = allDocs.find((d) => d.id === id)
      if (!doc) return
      patchDoc(id, { status: "uploaded", failureReason: undefined })
      simulateProcessing(id, doc.name)
    },
    deleteDoc: (id) => setAllDocs((ds) => ds.filter((d) => d.id !== id)),
    setSharing: (docId, userIds) => patchDoc(docId, { sharedWith: userIds }),
    createUser: (user) => {
      setUsers((us) => [...us, { ...user, id: newId(), active: true, lastSignIn: null }])
      logAction(`Created an account for ${user.name}`)
    },
    updateUser: (id, patch) => {
      const target = users.find((u) => u.id === id)
      setUsers((us) => us.map((u) => (u.id === id ? { ...u, ...patch } : u)))
      if (!target) return
      if (patch.role) logAction(`Changed ${target.name}'s role to ${patch.role === "admin" ? "Admin" : "User"}`)
      if (patch.active === false) logAction(`Deactivated ${target.name}`)
      if (patch.active === true) logAction(`Reactivated ${target.name}`)
    },
    setMaxUploadMb: (mb) => {
      logAction(`Changed the upload limit from ${maxUploadMb} MB to ${mb} MB`)
      setMaxUploadMbState(mb)
    },
    logAction,
  }

  return <StoreContext.Provider value={store}>{children}</StoreContext.Provider>
}

export function useStore(): Store {
  const store = useContext(StoreContext)
  if (!store) throw new Error("useStore must be used inside <PrototypeProvider>")
  return store
}

/** Owner or viewer. Admins see every document in the library, but only these are searched by default (SRS section 4). */
export function canAccess(doc: Doc, user: User): boolean {
  return doc.ownerId === user.id || doc.sharedWith.includes(user.id)
}

/** Owner or Admin: may share, retry and delete (SRS section 4) */
export function canManage(doc: Doc, user: User): boolean {
  return doc.ownerId === user.id || user.role === "admin"
}
