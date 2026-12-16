import { LoaderCircleIcon, RotateCwIcon, ServerCrashIcon } from "lucide-react"
import { Alert, AlertAction, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"

/** Shown instead of a page's content when its data couldn't be loaded (USB-01, USB-02). */
export function ServerErrorState({
  what,
  message,
  onRetry,
  retrying = false,
}: {
  what: string
  message?: string
  onRetry: () => void
  retrying?: boolean
}) {
  return (
    <Alert variant="destructive" role="alert">
      <ServerCrashIcon />
      <AlertTitle>Couldn't load {what}</AlertTitle>
      <AlertDescription>
        {message ?? "The server didn't respond. Check your connection and try again."} If this keeps happening, tell
        your Admin.
      </AlertDescription>
      <AlertAction>
        <Button size="sm" variant="outline" onClick={onRetry} disabled={retrying}>
          {retrying ? <LoaderCircleIcon className="animate-spin" /> : <RotateCwIcon />}
          Retry
        </Button>
      </AlertAction>
    </Alert>
  )
}

export function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-4 rounded-xl border p-4" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex items-center gap-4">
          <Skeleton className="size-8 rounded-lg" />
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="h-4 w-1/6" />
          <Skeleton className="ml-auto h-5 w-20 rounded-full" />
        </div>
      ))}
    </div>
  )
}

export function CardsSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-busy="true" aria-label="Loading">
      {Array.from({ length: count }, (_, i) => (
        <Skeleton key={i} className="h-24 rounded-xl" />
      ))}
    </div>
  )
}
