import type { ReactNode } from "react"
import { CircleAlertIcon, FileTextIcon, InfoIcon, RotateCwIcon, SparklesIcon, SquareIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import type { Citation, Message } from "@/mocks/data"

type CitationProps = {
  isAvailable: (citation: Citation) => boolean
  onOpenCitation: (citation: Citation) => void
}

/** Turns "[1]" markers into buttons that open the source */
function AnswerText({ message, streaming, isAvailable, onOpenCitation }: { message: Message; streaming: boolean } & CitationProps) {
  const parts = message.content.split(/(\[\d+\])/g)
  return (
    <p className="leading-relaxed whitespace-pre-wrap">
      {parts.map((part, i) => {
        const match = /^\[(\d+)\]$/.exec(part)
        if (!match) return <span key={i}>{part}</span>
        const citation = message.citations?.find((c) => c.n === Number(match[1]))
        if (!citation) {
          // Citations attach when the answer finishes streaming
          return (
            <span key={i} className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-md border px-1 align-text-top text-xs text-foreground/60">
              {match[1]}
            </span>
          )
        }
        const available = isAvailable(citation)
        return (
          <button
            key={i}
            type="button"
            onClick={() => onOpenCitation(citation)}
            aria-label={`Source ${citation.n}: ${citation.docName}${available ? "" : " (no longer available)"}`}
            className={cn(
              "mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-md border border-blue-200 bg-blue-50 px-1 align-text-top text-xs font-medium text-blue-700 outline-none hover:bg-blue-100 focus-visible:ring-3 focus-visible:ring-ring/50",
              !available && "border-zinc-200 bg-zinc-50 text-zinc-500 line-through",
            )}
          >
            {citation.n}
          </button>
        )
      })}
      {streaming && <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-foreground/60 align-text-bottom" aria-hidden />}
    </p>
  )
}

function SourcesList({ citations, isAvailable, onOpenCitation }: { citations: Citation[] } & CitationProps) {
  return (
    <div className="mt-3 grid gap-1.5">
      <p className="text-xs font-medium text-muted-foreground">Sources</p>
      <ul className="flex flex-wrap gap-1.5">
        {citations.map((c) => {
          const available = isAvailable(c)
          return (
            <li key={c.n}>
              <button
                type="button"
                onClick={() => onOpenCitation(c)}
                className="flex max-w-72 items-center gap-1.5 rounded-lg border px-2 py-1 text-left text-xs outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                <span className="font-medium text-blue-700">{c.n}</span>
                <FileTextIcon className="size-3.5 shrink-0 text-foreground/60" aria-hidden />
                {available ? (
                  <span className="truncate">
                    {c.docName}
                    {c.page !== null && `, p. ${c.page}`}
                  </span>
                ) : (
                  <span className="truncate text-foreground/70">
                    <span className="line-through">{c.docName}</span> · Source no longer available
                  </span>
                )}
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

function AssistantRow({ children }: { children: ReactNode }) {
  return (
    <div className="flex gap-3">
      <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
        <SparklesIcon className="size-3.5" aria-hidden />
      </span>
      <div className="min-w-0 flex-1 text-sm">{children}</div>
    </div>
  )
}

export function MessageView({
  message,
  streaming,
  isLast,
  onRetry,
  ...citationProps
}: {
  message: Message
  streaming: boolean
  isLast: boolean
  onRetry: () => void
} & CitationProps) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[80%] rounded-2xl rounded-br-md bg-muted px-3.5 py-2 text-sm whitespace-pre-wrap">{message.content}</p>
      </div>
    )
  }

  if (message.kind === "error") {
    return (
      <AssistantRow>
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-red-800" role="alert">
          <CircleAlertIcon className="size-4 shrink-0" aria-hidden />
          <p className="flex-1">{message.content}</p>
          {isLast && (
            <Button size="sm" variant="outline" onClick={onRetry}>
              <RotateCwIcon />
              Retry
            </Button>
          )}
        </div>
      </AssistantRow>
    )
  }

  if (message.kind === "not-found") {
    return (
      <AssistantRow>
        <div className="flex gap-2 rounded-lg border bg-muted/40 px-3 py-2">
          <InfoIcon className="mt-0.5 size-4 shrink-0 text-foreground/60" aria-hidden />
          <p className="leading-relaxed">
            {message.content}
            {streaming && <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-foreground/60 align-text-bottom" aria-hidden />}
          </p>
        </div>
      </AssistantRow>
    )
  }

  return (
    <AssistantRow>
      {message.content && (
        <AnswerText message={message} streaming={streaming} {...citationProps} />
      )}
      {message.kind === "stopped" && (
        <p className="mt-1 flex items-center gap-1.5 text-xs text-muted-foreground">
          <SquareIcon className="size-3" aria-hidden />
          {message.content ? "You stopped this answer." : "You stopped this answer before it started."}
        </p>
      )}
      {message.citations && message.citations.length > 0 && !streaming && (
        <SourcesList citations={message.citations} {...citationProps} />
      )}
    </AssistantRow>
  )
}
