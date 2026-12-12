import { useEffect, useRef, useState } from "react"
import type { FormEvent, KeyboardEvent, ReactNode } from "react"
import { Link, useLocation, useNavigate, useParams } from "react-router"
import {
  ArrowUpIcon,
  FileTextIcon,
  HistoryIcon,
  LoaderCircleIcon,
  MessageSquareIcon,
  SparklesIcon,
  SquareIcon,
  SquarePenIcon,
  UploadIcon,
} from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { Button, buttonVariants } from "@/components/ui/button"
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { useChat } from "@/lib/chat-store"
import { canAccess, useStore } from "@/lib/prototype-store"
import { useSimulatedLoading } from "@/lib/use-simulated-loading"
import { suggestedQuestions } from "@/mocks/data"
import type { Citation } from "@/mocks/data"
import { ConversationList } from "./conversation-list"
import { MessageView } from "./message-view"
import { ScopePicker } from "./scope-picker"
import { SourceSheet } from "./source-sheet"

type ChatLocationState = { question?: string; scopeDocIds?: string[] } | null

export function ChatPage() {
  const { conversationId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const { me, docs } = useStore()
  const chat = useChat()
  const loading = useSimulatedLoading()

  const state = location.state as ChatLocationState
  const conversation = conversationId ? chat.conversations.find((c) => c.id === conversationId) : undefined
  const phase = conversation ? chat.phases[conversation.id] : undefined
  const busy = Boolean(phase)

  const [text, setText] = useState("")
  const [draftScope, setDraftScope] = useState<string[] | null>(state?.scopeDocIds ?? null)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [source, setSource] = useState<Citation | null>(null)
  const [sourceOpen, setSourceOpen] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)
  const handledQuestion = useRef(false)

  // A question asked on the dashboard starts a new chat here
  useEffect(() => {
    if (handledQuestion.current || !state?.question) return
    handledQuestion.current = true
    const id = chat.startConversation(state.question, state.scopeDocIds ?? null)
    navigate(`/chat/${id}`, { replace: true })
  }, [state, chat, navigate])

  // Keep the newest message in view
  const lastContent = conversation?.messages[conversation.messages.length - 1]?.content
  useEffect(() => {
    const el = scrollRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [conversation?.messages.length, lastContent, phase])

  const scope = conversation ? (conversation.scopeDocIds ?? null) : draftScope
  const setScope = (next: string[] | null) => {
    if (conversation) chat.setScope(conversation.id, next)
    else setDraftScope(next)
  }
  const scopeCount =
    scope === null ? chat.searchableDocs.length : scope.filter((id) => chat.pickableDocs.some((d) => d.id === id)).length
  const noDocuments = chat.pickableDocs.length === 0
  const canSend = text.trim() !== "" && !busy && scopeCount > 0

  const send = (question: string) => {
    const q = question.trim()
    if (!q || busy || scopeCount === 0) return
    setText("")
    if (conversation) {
      chat.ask(conversation.id, q)
    } else {
      const id = chat.startConversation(q, draftScope)
      navigate(`/chat/${id}`)
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    send(text)
  }

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      send(text)
    }
  }

  // HIS-04: deleted, revoked or (in the demo) not-yet-uploaded sources can't be opened
  const isAvailable = (c: Citation) =>
    c.docId !== null && docs.some((d) => d.id === c.docId && (canAccess(d, me) || me.role === "admin"))

  const openCitation = (c: Citation) => {
    setSource(c)
    setSourceOpen(true)
  }

  const missing = conversationId && !conversation && !loading

  let content: ReactNode
  if (loading) {
    content = (
      <div className="mx-auto grid w-full max-w-3xl gap-6 p-6" aria-busy="true" aria-label="Loading">
        <Skeleton className="ml-auto h-10 w-2/3 rounded-2xl" />
        <Skeleton className="h-24 w-full rounded-xl" />
        <Skeleton className="ml-auto h-10 w-1/2 rounded-2xl" />
      </div>
    )
  } else if (missing) {
    content = (
      <div className="mx-auto w-full max-w-3xl p-6">
        <EmptyState
          icon={MessageSquareIcon}
          title="This chat doesn't exist"
          description="It may have been deleted. Your other chats are in the history list."
          action={
            <Link to="/chat" className={buttonVariants({ variant: "outline" })}>
              Start a new chat
            </Link>
          }
        />
      </div>
    )
  } else if (!conversation && noDocuments) {
    content = (
      <div className="mx-auto w-full max-w-3xl p-6">
        <EmptyState
          icon={FileTextIcon}
          title="No documents to search yet"
          description="Upload a PDF or TXT file and wait until it shows Ready. Then come back and ask about it."
          action={
            <Link to="/documents" state={{ openUpload: true }} className={buttonVariants()}>
              <UploadIcon />
              Upload a document
            </Link>
          }
        />
      </div>
    )
  } else if (!conversation) {
    content = (
      <div className="mx-auto flex w-full max-w-2xl flex-col items-center gap-6 px-6 py-12 text-center">
        <span className="flex size-12 items-center justify-center rounded-full bg-primary text-primary-foreground">
          <SparklesIcon className="size-5" aria-hidden />
        </span>
        <div className="space-y-1">
          <h1 className="text-xl font-semibold tracking-tight">Ask about your documents</h1>
          <p className="text-sm text-muted-foreground">
            Answers come only from documents you can access, with numbered citations you can check.
          </p>
        </div>
        <div className="grid w-full gap-2">
          {suggestedQuestions.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => send(q)}
              disabled={scopeCount === 0}
              className="rounded-lg border px-3 py-2 text-left text-sm outline-none hover:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>
      </div>
    )
  } else {
    content = (
      <div className="mx-auto grid w-full max-w-3xl gap-6 px-4 py-6 md:px-6">
        {conversation.messages.map((m, i) => {
          const isLast = i === conversation.messages.length - 1
          return (
            <MessageView
              key={m.id}
              message={m}
              isLast={isLast}
              streaming={isLast && phase === "streaming" && m.role === "assistant"}
              onRetry={() => chat.retry(conversation.id)}
              isAvailable={isAvailable}
              onOpenCitation={openCitation}
            />
          )
        })}
        {(phase === "searching" || phase === "writing") && (
          <div className="flex items-center gap-3 text-sm text-foreground/75" role="status">
            <span className="flex size-7 items-center justify-center rounded-full bg-muted">
              <LoaderCircleIcon className="size-4 animate-spin" aria-hidden />
            </span>
            {phase === "searching" ? `Searching ${scopeCount} document${scopeCount === 1 ? "" : "s"}…` : "Writing the answer…"}
          </div>
        )}
      </div>
    )
  }

  const showComposer = !loading && !missing && !(noDocuments && !conversation)

  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 border-r lg:block">
        <ConversationList activeId={conversation?.id} loading={loading} />
      </aside>

      <section className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-2 border-b px-4 py-2">
          <Button variant="ghost" size="icon-sm" className="lg:hidden" aria-label="Chat history" onClick={() => setHistoryOpen(true)}>
            <HistoryIcon />
          </Button>
          <h2 className="min-w-0 flex-1 truncate text-sm font-medium">{conversation ? conversation.title : "New chat"}</h2>
          {conversation && (
            <Link to="/chat" className={buttonVariants({ variant: "ghost", size: "sm" })}>
              <SquarePenIcon />
              New chat
            </Link>
          )}
        </header>

        <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto">
          {content}
        </div>

        {showComposer && (
          <form onSubmit={onSubmit} className="mx-auto w-full max-w-3xl px-4 pb-4 md:px-6">
            <div className="rounded-xl border bg-background p-1.5 shadow-xs focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/30">
              <Textarea
                aria-label="Your question"
                placeholder={busy ? "Wait for the answer to finish, or stop it." : "Ask a question about your documents"}
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={onKeyDown}
                maxLength={2000}
                rows={2}
                className="min-h-0 resize-none border-0 bg-transparent px-2 shadow-none focus-visible:ring-0 dark:bg-transparent"
              />
              <div className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <ScopePicker
                    scope={scope}
                    onChange={setScope}
                    searchableDocs={chat.searchableDocs}
                    pickableDocs={chat.pickableDocs}
                  />
                </div>
                {busy && conversation ? (
                  <Button type="button" variant="outline" size="sm" onClick={() => chat.stop(conversation.id)}>
                    <SquareIcon className="fill-current" />
                    Stop
                  </Button>
                ) : (
                  <Button type="submit" size="sm" disabled={!canSend}>
                    <ArrowUpIcon />
                    Send
                  </Button>
                )}
              </div>
            </div>
            <p className="mt-2 text-center text-xs text-muted-foreground">
              {scopeCount === 0
                ? "Pick at least one Ready document to search."
                : "Answers come from a local AI model and can be wrong. Check the citations."}
            </p>
          </form>
        )}
      </section>

      <Sheet open={historyOpen} onOpenChange={setHistoryOpen}>
        <SheetContent side="left" className="gap-0 p-0 pt-10 data-[side=left]:w-72">
          <SheetTitle className="sr-only">Chat history</SheetTitle>
          <ConversationList activeId={conversation?.id} loading={loading} onNavigate={() => setHistoryOpen(false)} />
        </SheetContent>
      </Sheet>

      <SourceSheet
        citation={source}
        available={source ? isAvailable(source) : false}
        open={sourceOpen}
        onOpenChange={setSourceOpen}
      />
    </div>
  )
}
