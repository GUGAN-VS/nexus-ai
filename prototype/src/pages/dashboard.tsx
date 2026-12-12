import { useState } from "react"
import type { FormEvent, ReactNode } from "react"
import { Link, useNavigate } from "react-router"
import {
  ArrowRightIcon,
  CircleAlertIcon,
  CircleCheckIcon,
  FileTextIcon,
  LoaderCircleIcon,
  MessageSquareIcon,
  SendHorizontalIcon,
  Share2Icon,
  UploadIcon,
} from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { Page, PageHeader } from "@/components/page-header"
import { CardsSkeleton, ServerErrorState } from "@/components/page-states"
import { StatusBadge } from "@/components/status-badge"
import { Alert, AlertAction, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { useChat } from "@/lib/chat-store"
import { useStore } from "@/lib/prototype-store"
import { useSimulatedLoading } from "@/lib/use-simulated-loading"

function greeting(): string {
  const hour = new Date().getHours()
  if (hour < 12) return "Good morning"
  if (hour < 17) return "Good afternoon"
  return "Good evening"
}

function StatCard({ label, value, icon, to }: { label: string; value: number; icon: ReactNode; to: string }) {
  return (
    <Link to={to} className="rounded-xl outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
      <Card size="sm" className="h-full transition-colors hover:bg-muted/40">
        <CardContent className="flex items-center justify-between gap-3">
          <div>
            <p className="text-sm text-muted-foreground">{label}</p>
            <p className="text-2xl font-semibold tabular-nums">{value}</p>
          </div>
          {icon}
        </CardContent>
      </Card>
    </Link>
  )
}

function GetStarted() {
  const navigate = useNavigate()
  const steps = [
    { title: "Upload a document", text: "PDF or TXT files. Scanned PDFs aren't supported yet." },
    { title: "Wait until it's Ready", text: "Nexus AI reads and indexes it. This usually takes under 3 minutes." },
    { title: "Ask a question", text: "Answers come only from your documents, with citations you can check." },
  ]
  return (
    <Card>
      <CardHeader>
        <CardTitle>Get started</CardTitle>
        <CardDescription>You don't have any documents yet, and nobody has shared one with you.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-6">
        <ol className="grid gap-4 sm:grid-cols-3">
          {steps.map((step, i) => (
            <li key={step.title} className="flex gap-3">
              <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-medium text-primary-foreground">
                {i + 1}
              </span>
              <div>
                <p className="text-sm font-medium">{step.title}</p>
                <p className="text-sm text-muted-foreground">{step.text}</p>
              </div>
            </li>
          ))}
        </ol>
        <div>
          <Button onClick={() => navigate("/documents", { state: { openUpload: true } })}>
            <UploadIcon />
            Upload a document
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

export function DashboardPage() {
  const { me, docs, users, demo } = useStore()
  const { conversations, searchableDocs } = useChat()
  const loading = useSimulatedLoading()
  const navigate = useNavigate()
  const [question, setQuestion] = useState("")

  const mine = docs.filter((d) => d.ownerId === me.id)
  const sharedWithMe = docs.filter((d) => d.ownerId !== me.id && d.sharedWith.includes(me.id))
  const accessible = [...mine, ...sharedWithMe]
  const processing = accessible.filter((d) => d.status === "uploaded" || d.status === "processing").length
  const failedMine = mine.filter((d) => d.status === "failed")
  const ownerName = (id: string) => users.find((u) => u.id === id)?.name ?? "Unknown"

  const ask = (e: FormEvent) => {
    e.preventDefault()
    const text = question.trim()
    if (!text) return
    navigate("/chat", { state: { question: text } })
  }

  let body: ReactNode
  if (demo.serverError) {
    body = <ServerErrorState what="your dashboard" />
  } else if (loading) {
    body = (
      <>
        <Skeleton className="h-28 rounded-xl" />
        <CardsSkeleton />
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-56 rounded-xl" />
          <Skeleton className="h-56 rounded-xl" />
        </div>
      </>
    )
  } else if (accessible.length === 0) {
    body = <GetStarted />
  } else {
    body = (
      <>
        <Card>
          <CardHeader>
            <CardTitle>Ask your documents</CardTitle>
            <CardDescription>
              {searchableDocs.length > 0
                ? `Searches ${searchableDocs.length} Ready document${searchableDocs.length === 1 ? "" : "s"} you can access.`
                : "None of your documents are Ready yet. You can ask once one is."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={ask} className="flex gap-2">
              <Input
                aria-label="Your question"
                placeholder="For example: How many days of annual leave do new employees get?"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={searchableDocs.length === 0}
                className="h-9"
              />
              <Button type="submit" size="lg" disabled={!question.trim() || searchableDocs.length === 0}>
                <SendHorizontalIcon />
                Ask
              </Button>
            </form>
          </CardContent>
        </Card>

        {failedMine.length > 0 && (
          <Alert variant="destructive">
            <CircleAlertIcon />
            <AlertTitle>
              {failedMine.length === 1 ? "1 document couldn't be processed" : `${failedMine.length} documents couldn't be processed`}
            </AlertTitle>
            <AlertDescription>Open Documents to see why, then retry or delete it.</AlertDescription>
            <AlertAction>
              <Link to="/documents" className={buttonVariants({ variant: "outline", size: "sm" })}>
                View
              </Link>
            </AlertAction>
          </Alert>
        )}

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Ready to ask"
            value={searchableDocs.length}
            to="/documents"
            icon={<CircleCheckIcon className="size-5 text-green-700" aria-hidden />}
          />
          <StatCard
            label="Processing"
            value={processing}
            to="/documents"
            icon={<LoaderCircleIcon className="size-5 text-blue-700" aria-hidden />}
          />
          <StatCard
            label="Failed"
            value={failedMine.length}
            to="/documents"
            icon={<CircleAlertIcon className="size-5 text-red-700" aria-hidden />}
          />
          <StatCard
            label="Shared with you"
            value={sharedWithMe.length}
            to="/documents"
            icon={<Share2Icon className="size-5 text-foreground/60" aria-hidden />}
          />
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Recent chats</CardTitle>
              <CardAction>
                <Link to="/chat" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                  New chat
                  <ArrowRightIcon />
                </Link>
              </CardAction>
            </CardHeader>
            <CardContent>
              {conversations.length === 0 ? (
                <EmptyState
                  icon={MessageSquareIcon}
                  title="No chats yet"
                  description="Ask a question above. Your chats are private to you."
                  className="py-8"
                />
              ) : (
                <ul className="divide-y">
                  {conversations.slice(0, 4).map((c) => (
                    <li key={c.id}>
                      <Link
                        to={`/chat/${c.id}`}
                        className="flex items-center justify-between gap-3 rounded-md py-2.5 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                      >
                        <span className="flex min-w-0 items-center gap-2">
                          <MessageSquareIcon className="size-4 shrink-0 text-foreground/60" aria-hidden />
                          <span className="truncate text-sm font-medium">{c.title}</span>
                        </span>
                        <span className="shrink-0 text-xs text-muted-foreground">{c.updatedAt}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Shared with you</CardTitle>
              <CardAction>
                <Link to="/documents" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                  All documents
                  <ArrowRightIcon />
                </Link>
              </CardAction>
            </CardHeader>
            <CardContent>
              {sharedWithMe.length === 0 ? (
                <EmptyState
                  icon={Share2Icon}
                  title="Nothing shared with you yet"
                  description="When someone shares a document with you, it shows up here."
                  className="py-8"
                />
              ) : (
                <ul className="divide-y">
                  {sharedWithMe.slice(0, 4).map((d) => (
                    <li key={d.id} className="flex items-center justify-between gap-3 py-2.5">
                      <span className="flex min-w-0 items-center gap-2">
                        <FileTextIcon className="size-4 shrink-0 text-foreground/60" aria-hidden />
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-medium">{d.name}</span>
                          <span className="block text-xs text-muted-foreground">From {ownerName(d.ownerId)}</span>
                        </span>
                      </span>
                      <StatusBadge status={d.status} />
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </div>
      </>
    )
  }

  return (
    <Page>
      <PageHeader title={`${greeting()}, ${me.name.split(" ")[0]}`} description="Ask a question, or check on your documents." />
      {body}
    </Page>
  )
}
