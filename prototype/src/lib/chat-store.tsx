import { createContext, useContext, useRef, useState } from "react"
import type { ReactNode } from "react"
import { NOT_FOUND_REPLY, scriptedAnswers, seedConversations } from "@/mocks/data"
import type { Citation, Conversation, Doc, Message } from "@/mocks/data"
import { canAccess, useStore } from "@/lib/prototype-store"
import { newId } from "@/lib/format"

// Simulated chat. There is no model: a question either matches a scripted answer
// (when its cited documents are in scope) or gets the "not found" reply (CHT-06).

export type Phase = "searching" | "writing" | "streaming"

type ChatStore = {
  conversations: Conversation[]
  phases: Record<string, Phase>
  /** Ready documents the user owns or that are shared with them: searched by default */
  searchableDocs: Doc[]
  /** Documents the user may pick for a chat. Admins can also add anyone's Ready documents (SRS section 4, note). */
  pickableDocs: Doc[]
  startConversation: (question: string, scopeDocIds: string[] | null) => string
  ask: (conversationId: string, question: string) => void
  stop: (conversationId: string) => void
  retry: (conversationId: string) => void
  rename: (conversationId: string, title: string) => void
  remove: (conversationId: string) => void
  setScope: (conversationId: string, scopeDocIds: string[] | null) => void
}

const ChatContext = createContext<ChatStore | null>(null)

const SEARCH_MS = 1300
const WRITE_MS = 900
const WORD_MS = 55

function titleFrom(question: string): string {
  const text = question.trim().replace(/\s+/g, " ")
  return text.length > 48 ? `${text.slice(0, 47).trimEnd()}…` : text
}

export function ChatProvider({ children }: { children: ReactNode }) {
  const { demo, docs, me } = useStore()
  const [all, setAll] = useState<Conversation[]>(seedConversations)
  const [phases, setPhases] = useState<Record<string, Phase>>({})
  const timers = useRef(new Map<string, number[]>())
  const pendingCitations = useRef(new Map<string, Citation[]>())

  const conversations = demo.emptyData ? all.filter((c) => c.addedInSession) : all
  const searchableDocs = docs.filter((d) => d.status === "ready" && canAccess(d, me))
  const pickableDocs = me.role === "admin" ? docs.filter((d) => d.status === "ready") : searchableDocs

  const resolveScope = (scope: string[] | null | undefined): string[] =>
    scope == null
      ? searchableDocs.map((d) => d.id)
      : scope.filter((id) => pickableDocs.some((d) => d.id === id))

  const schedule = (conversationId: string, fn: () => void, ms: number) => {
    const id = window.setTimeout(fn, ms)
    timers.current.set(conversationId, [...(timers.current.get(conversationId) ?? []), id])
  }

  const clearTimers = (conversationId: string) => {
    timers.current.get(conversationId)?.forEach((id) => window.clearTimeout(id))
    timers.current.delete(conversationId)
  }

  const setPhase = (conversationId: string, phase: Phase | null) =>
    setPhases((p) => {
      const next = { ...p }
      if (phase) next[conversationId] = phase
      else delete next[conversationId]
      return next
    })

  const patchConversation = (conversationId: string, fn: (c: Conversation) => Conversation) =>
    setAll((cs) => cs.map((c) => (c.id === conversationId ? fn(c) : c)))

  const appendMessage = (conversationId: string, message: Message) =>
    patchConversation(conversationId, (c) => ({ ...c, messages: [...c.messages, message] }))

  const patchMessage = (conversationId: string, messageId: string, patch: Partial<Message>) =>
    patchConversation(conversationId, (c) => ({
      ...c,
      messages: c.messages.map((m) => (m.id === messageId ? { ...m, ...patch } : m)),
    }))

  /** Searching -> writing -> word-by-word streaming */
  const runAnswer = (conversationId: string, question: string, scopeIds: string[]) => {
    const failing = demo.serverError
    setPhase(conversationId, "searching")

    schedule(conversationId, () => {
      if (failing) {
        appendMessage(conversationId, {
          id: newId(),
          role: "assistant",
          kind: "error",
          content: "Couldn't get an answer because the server didn't respond. Your question is saved. Try again in a moment.",
        })
        setPhase(conversationId, null)
        timers.current.delete(conversationId)
        return
      }
      setPhase(conversationId, "writing")

      schedule(conversationId, () => {
        const scripted = scriptedAnswers.find((s) => s.match.test(question))?.answer
        const usable = scripted?.citations.every((c) => c.docId !== null && scopeIds.includes(c.docId))
        const final =
          scripted && usable
            ? { kind: "answer" as const, content: scripted.content, citations: scripted.citations }
            : { kind: "not-found" as const, content: NOT_FOUND_REPLY, citations: undefined }

        const messageId = newId()
        if (final.citations) pendingCitations.current.set(messageId, final.citations)
        appendMessage(conversationId, { id: messageId, role: "assistant", kind: final.kind, content: "" })
        setPhase(conversationId, "streaming")

        const words = final.content.match(/\S+\s*/g) ?? []
        words.forEach((_, i) => {
          schedule(
            conversationId,
            () => {
              const done = i === words.length - 1
              patchMessage(conversationId, messageId, {
                content: words.slice(0, i + 1).join(""),
                ...(done ? { citations: final.citations } : {}),
              })
              if (done) {
                pendingCitations.current.delete(messageId)
                setPhase(conversationId, null)
                timers.current.delete(conversationId)
              }
            },
            (i + 1) * WORD_MS,
          )
        })
      }, WRITE_MS)
    }, SEARCH_MS)
  }

  const askWithScope = (conversationId: string, question: string, scope: string[] | null | undefined) => {
    patchConversation(conversationId, (c) => ({
      ...c,
      updatedAt: "Just now",
      messages: [...c.messages, { id: newId(), role: "user", content: question }],
    }))
    // Newest first (HIS-02)
    setAll((cs) => {
      const current = cs.find((c) => c.id === conversationId)
      return current ? [current, ...cs.filter((c) => c.id !== conversationId)] : cs
    })
    runAnswer(conversationId, question, resolveScope(scope))
  }

  const store: ChatStore = {
    conversations,
    phases,
    searchableDocs,
    pickableDocs,
    startConversation: (question, scopeDocIds) => {
      const id = newId()
      setAll((cs) => [
        { id, title: titleFrom(question), updatedAt: "Just now", messages: [], scopeDocIds, addedInSession: true },
        ...cs,
      ])
      askWithScope(id, question, scopeDocIds)
      return id
    },
    ask: (conversationId, question) => {
      const scope = all.find((c) => c.id === conversationId)?.scopeDocIds
      askWithScope(conversationId, question, scope)
    },
    stop: (conversationId) => {
      const phase = phases[conversationId]
      clearTimers(conversationId)
      setPhase(conversationId, null)
      patchConversation(conversationId, (c) => {
        const last = c.messages[c.messages.length - 1]
        if (phase === "streaming" && last?.role === "assistant") {
          // Keep the partial answer and only the citations it already mentions
          const cited = (pendingCitations.current.get(last.id) ?? []).filter((ct) => last.content.includes(`[${ct.n}]`))
          pendingCitations.current.delete(last.id)
          const messages = c.messages.slice(0, -1)
          return { ...c, messages: [...messages, { ...last, kind: "stopped", citations: cited.length ? cited : undefined }] }
        }
        return { ...c, messages: [...c.messages, { id: newId(), role: "assistant", kind: "stopped", content: "" }] }
      })
    },
    retry: (conversationId) => {
      const conversation = all.find((c) => c.id === conversationId)
      if (!conversation) return
      const lastQuestion = [...conversation.messages].reverse().find((m) => m.role === "user")
      if (!lastQuestion) return
      patchConversation(conversationId, (c) => ({
        ...c,
        messages: c.messages.filter((m, i) => !(i === c.messages.length - 1 && m.kind === "error")),
      }))
      runAnswer(conversationId, lastQuestion.content, resolveScope(conversation.scopeDocIds))
    },
    rename: (conversationId, title) => patchConversation(conversationId, (c) => ({ ...c, title })),
    remove: (conversationId) => {
      clearTimers(conversationId)
      setPhase(conversationId, null)
      setAll((cs) => cs.filter((c) => c.id !== conversationId))
    },
    setScope: (conversationId, scopeDocIds) => patchConversation(conversationId, (c) => ({ ...c, scopeDocIds })),
  }

  return <ChatContext.Provider value={store}>{children}</ChatContext.Provider>
}

export function useChat(): ChatStore {
  const store = useContext(ChatContext)
  if (!store) throw new Error("useChat must be used inside <ChatProvider>")
  return store
}
