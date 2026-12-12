// Mock data for the prototype. Nothing here comes from a real backend.
// The shapes follow docs/DATABASE.md loosely, so screens can move to the real API later.

export type Role = "admin" | "user"
export type DocStatus = "uploaded" | "processing" | "ready" | "failed"

export type User = {
  id: string
  name: string
  email: string
  role: Role
  active: boolean
  lastSignIn: string | null
}

export type Doc = {
  id: string
  name: string
  sizeBytes: number
  ownerId: string
  uploadedAt: string
  status: DocStatus
  failureReason?: string
  sharedWith: string[]
  /** Uploaded during this prototype session (still shown in "new user" demo mode). */
  addedInSession?: boolean
}

export type Citation = {
  n: number
  /** null when the cited document no longer exists */
  docId: string | null
  docName: string
  /** null for TXT files, which have no pages */
  page: number | null
  excerpt: string
}

export type Message = {
  id: string
  role: "user" | "assistant"
  content: string
  citations?: Citation[]
  kind?: "answer" | "not-found" | "stopped" | "error"
}

export type Conversation = {
  id: string
  title: string
  updatedAt: string
  messages: Message[]
  /** Documents this chat searches; null means every Ready document the user can access (CHT-08) */
  scopeDocIds?: string[] | null
  /** Started during this prototype session (still shown in "new user" demo mode). */
  addedInSession?: boolean
}

export type AuditEntry = {
  id: string
  at: string
  actor: string
  action: string
}

export const CURRENT_USER_ID = "u1"

export const seedUsers: User[] = [
  { id: "u1", name: "Asha Menon", email: "asha.menon@example.com", role: "admin", active: true, lastSignIn: "Today, 09:15" },
  { id: "u2", name: "Ravi Kumar", email: "ravi.kumar@example.com", role: "user", active: true, lastSignIn: "Today, 08:50" },
  { id: "u3", name: "Meera Nair", email: "meera.nair@example.com", role: "user", active: true, lastSignIn: "Yesterday" },
  { id: "u4", name: "Karthik Subramanian", email: "karthik.s@example.com", role: "user", active: true, lastSignIn: "8 Dec 2026" },
  { id: "u5", name: "Arjun Das", email: "arjun.das@example.com", role: "user", active: true, lastSignIn: "10 Dec 2026" },
  { id: "u6", name: "Divya Prakash", email: "divya.prakash@example.com", role: "user", active: false, lastSignIn: "2 Nov 2026" },
  { id: "u7", name: "Neha Iyer", email: "neha.iyer@example.com", role: "user", active: true, lastSignIn: null },
]

export const SCANNED_PDF_REASON = "Scanned or image-only PDFs are not supported yet."

export const seedDocs: Doc[] = [
  { id: "d1", name: "Employee Handbook 2026.pdf", sizeBytes: 2_516_582, ownerId: "u1", uploadedAt: "28 Nov 2026", status: "ready", sharedWith: ["u3", "u2"] },
  { id: "d2", name: "Leave Policy.pdf", sizeBytes: 655_360, ownerId: "u1", uploadedAt: "2 Dec 2026", status: "ready", sharedWith: [] },
  { id: "d3", name: "IT Security Guidelines.pdf", sizeBytes: 3_250_585, ownerId: "u1", uploadedAt: "Today", status: "processing", sharedWith: [] },
  { id: "d4", name: "Vendor Contract (scanned).pdf", sizeBytes: 6_081_741, ownerId: "u1", uploadedAt: "Today", status: "failed", failureReason: SCANNED_PDF_REASON, sharedWith: [] },
  { id: "d12", name: "Board Minutes Nov 2026.pdf", sizeBytes: 905_216, ownerId: "u1", uploadedAt: "Yesterday", status: "failed", failureReason: "Processing was interrupted. Retry to process it again.", sharedWith: [] },
  { id: "d5", name: "Onboarding Checklist.txt", sizeBytes: 12_288, ownerId: "u1", uploadedAt: "20 Nov 2026", status: "ready", sharedWith: ["u7"] },
  { id: "d6", name: "Travel and Expense Policy.pdf", sizeBytes: 1_153_434, ownerId: "u1", uploadedAt: "Today", status: "uploaded", sharedWith: [] },
  { id: "d7", name: "Q3 Sales Report.pdf", sizeBytes: 1_887_436, ownerId: "u3", uploadedAt: "10 Dec 2026", status: "ready", sharedWith: ["u1"] },
  { id: "d8", name: "Product Roadmap 2027.pdf", sizeBytes: 4_404_019, ownerId: "u2", uploadedAt: "6 Dec 2026", status: "ready", sharedWith: ["u1", "u5"] },
  { id: "d9", name: "Customer Support Playbook.txt", sizeBytes: 48_128, ownerId: "u5", uploadedAt: "1 Dec 2026", status: "ready", sharedWith: ["u1"] },
  { id: "d10", name: "Interview Notes.txt", sizeBytes: 8_192, ownerId: "u2", uploadedAt: "9 Dec 2026", status: "ready", sharedWith: [] },
  { id: "d11", name: "Marketing Plan 2027.pdf", sizeBytes: 2_202_009, ownerId: "u3", uploadedAt: "7 Dec 2026", status: "ready", sharedWith: [] },
]

const leaveCitations: Citation[] = [
  {
    n: 1,
    docId: "d2",
    docName: "Leave Policy.pdf",
    page: 3,
    excerpt:
      "Every employee is entitled to eighteen (18) days of annual leave per calendar year. Leave is credited monthly at the rate of 1.5 days, starting from the employee's date of joining.",
  },
  {
    n: 2,
    docId: "d2",
    docName: "Leave Policy.pdf",
    page: 5,
    excerpt:
      "A maximum of ten (10) days of unused annual leave may be carried forward to the following year. Any balance above this limit lapses on 31 December.",
  },
]

const noticeExcerpt =
  "After confirmation, either party may end employment by giving sixty (60) days' written notice, or salary in lieu of the notice period."

const laptopCitation: Citation = {
  n: 1,
  docId: "d1",
  docName: "Employee Handbook 2026.pdf",
  page: 31,
  excerpt:
    "Personal laptops may be used for work only after enrolment in the company's device management system. The VPN client must be active whenever company systems are accessed, and customer data must not be stored offline on personal devices.",
}

const salesCitation: Citation = {
  n: 1,
  docId: "d7",
  docName: "Q3 Sales Report.pdf",
  page: 2,
  excerpt:
    "Q3 revenue reached ₹4.2 crore, up 18% on Q2, driven mainly by renewals in the enterprise segment.",
}

export const NOT_FOUND_REPLY =
  "I couldn't find this in your documents. Try rephrasing the question, or check which documents this chat searches."

export const seedConversations: Conversation[] = [
  {
    id: "c1",
    title: "Notice period",
    updatedAt: "Today, 10:42",
    messages: [
      { id: "c1m1", role: "user", content: "What is the notice period for permanent employees?" },
      {
        id: "c1m2",
        role: "assistant",
        kind: "answer",
        content:
          "Permanent employees serve a notice period of 60 days [1]. The earlier handbook also described a shorter notice period during probation [2].",
        citations: [
          { n: 1, docId: "d1", docName: "Employee Handbook 2026.pdf", page: 12, excerpt: noticeExcerpt },
          // Cites a document that was deleted later, to show "Source no longer available" (HIS-04)
          { n: 2, docId: null, docName: "Employee Handbook 2025.pdf", page: 14, excerpt: "" },
        ],
      },
      { id: "c1m3", role: "user", content: "What was our share price last quarter?" },
      { id: "c1m4", role: "assistant", kind: "not-found", content: NOT_FOUND_REPLY },
    ],
  },
  {
    id: "c2",
    title: "Laptop and VPN rules",
    updatedAt: "Yesterday",
    messages: [
      { id: "c2m1", role: "user", content: "Can I use a personal laptop for work?" },
      {
        id: "c2m2",
        role: "assistant",
        kind: "answer",
        content:
          "Yes, but only after IT has enrolled it in device management, and the VPN client must be on whenever you use company systems [1]. Customer data must not be stored offline on a personal laptop [1].",
        citations: [laptopCitation],
      },
    ],
  },
  {
    id: "c3",
    title: "Q3 sales highlights",
    updatedAt: "9 Dec 2026",
    messages: [
      { id: "c3m1", role: "user", content: "What were the Q3 sales highlights?" },
      {
        id: "c3m2",
        role: "assistant",
        kind: "answer",
        content: "Q3 revenue was ₹4.2 crore, 18% higher than Q2. Most of the growth came from enterprise renewals [1].",
        citations: [salesCitation],
      },
    ],
  },
  {
    id: "c4",
    title: "Leave during probation",
    updatedAt: "5 Dec 2026",
    messages: [
      { id: "c4m1", role: "user", content: "Can I take leave during probation?" },
      {
        id: "c4m2",
        role: "assistant",
        kind: "answer",
        content:
          "Yes. Leave builds up from your joining date, but you can take at most 3 days before you're confirmed [1].",
        citations: [
          {
            n: 1,
            docId: "d2",
            docName: "Leave Policy.pdf",
            page: 4,
            excerpt:
              "Employees on probation accrue annual leave from the date of joining but may avail a maximum of three (3) days before confirmation.",
          },
        ],
      },
    ],
  },
]

export type ScriptedAnswer = { content: string; citations: Citation[] }

/** The prototype has no model: questions matching these patterns get a scripted answer; anything else gets "not found". */
export const scriptedAnswers: { match: RegExp; answer: ScriptedAnswer }[] = [
  {
    match: /leave|holiday|vacation/i,
    answer: {
      content:
        "New employees get 18 days of annual leave a year, credited at 1.5 days for each month from their joining date [1]. Up to 10 unused days can be carried forward into the next year; anything above that lapses on 31 December [2].",
      citations: leaveCitations,
    },
  },
  {
    match: /notice|resign/i,
    answer: {
      content: "Permanent employees serve a notice period of 60 days, or the company pays salary in place of the notice [1].",
      citations: [{ n: 1, docId: "d1", docName: "Employee Handbook 2026.pdf", page: 12, excerpt: noticeExcerpt }],
    },
  },
  {
    match: /laptop|vpn|device/i,
    answer: {
      content:
        "You can, once IT has enrolled the laptop in device management. Keep the VPN on while using company systems, and don't store customer data offline on it [1].",
      citations: [laptopCitation],
    },
  },
  {
    match: /sales|revenue|q3/i,
    answer: {
      content: "Q3 revenue was ₹4.2 crore, up 18% on Q2, mostly from enterprise renewals [1].",
      citations: [salesCitation],
    },
  },
]

export const suggestedQuestions = [
  "How many days of annual leave do new employees get?",
  "What is the notice period for permanent employees?",
  "Can I use a personal laptop for work?",
]

export const seedAudit: AuditEntry[] = [
  { id: "a1", at: "Today, 09:20", actor: "Asha Menon", action: "Reset the password for Neha Iyer" },
  { id: "a2", at: "Yesterday", actor: "Asha Menon", action: "Created an account for Neha Iyer" },
  { id: "a3", at: "2 Nov 2026", actor: "Asha Menon", action: "Deactivated Divya Prakash" },
  { id: "a4", at: "28 Oct 2026", actor: "Asha Menon", action: "Changed the upload limit from 10 MB to 20 MB" },
]
