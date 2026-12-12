import { useState } from "react"
import { LoaderCircleIcon, RotateCwIcon, ServerCrashIcon } from "lucide-react"
import { Alert, AlertAction, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { useStore } from "@/lib/prototype-store"

/** Shown instead of a page's content when "Server error" is on in the demo panel (USB-01, USB-02). */
export function ServerErrorState({ what }: { what: string }) {
  const { setDemo } = useStore()
  const [retrying, setRetrying] = useState(false)

  // In the prototype, Retry always works: it turns "Server error" off again.
  const retry = () => {
    setRetrying(true)
    window.setTimeout(() => {
      setRetrying(false)
      setDemo({ serverError: false })
    }, 1000)
  }

  return (
    <Alert variant="destructive" role="alert">
      <ServerCrashIcon />
      <AlertTitle>Couldn't load {what}</AlertTitle>
      <AlertDescription>
        The server didn't respond. Check your connection and try again. If this keeps happening, tell your Admin.
      </AlertDescription>
      <AlertAction>
        <Button size="sm" variant="outline" onClick={retry} disabled={retrying}>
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
