import { useEffect, useState } from "react"
import { CircleCheckIcon, ExternalLinkIcon, LoaderCircleIcon, RotateCwIcon, ServerCrashIcon } from "lucide-react"
import { NexusLogo } from "@/components/nexus-logo"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { ApiError, api } from "@/lib/api"
import type { HealthResponse } from "@/lib/api-types"

type Check =
  { state: "checking" } | { state: "connected"; ms: number } | { state: "failed"; message: string; status: number }

/**
 * Temporary home page for Phase 3: shows whether the frontend can reach the API through the dev proxy.
 * The dashboard replaces it in Phase 7.
 */
export function ApiCheckPage() {
  const [check, setCheck] = useState<Check>({ state: "checking" })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    // In development, StrictMode runs every effect twice to expose missing clean-up,
    // so two requests go out. `ignore` lets only the latest run update the page.
    let ignore = false
    const started = performance.now()

    api.get<HealthResponse>("/health").then(
      () => {
        if (!ignore) setCheck({ state: "connected", ms: Math.round(performance.now() - started) })
      },
      (error: unknown) => {
        if (ignore) return
        if (error instanceof ApiError) setCheck({ state: "failed", message: error.message, status: error.status })
        else setCheck({ state: "failed", message: String(error), status: 0 })
      },
    )

    return () => {
      ignore = true
    }
  }, [attempt])

  const checkAgain = () => {
    setCheck({ state: "checking" })
    setAttempt((n) => n + 1)
  }

  return (
    <main className="flex min-h-svh flex-col items-center justify-center gap-6 bg-muted/40 p-4">
      <NexusLogo className="text-lg" />
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Connection check</CardTitle>
          <CardDescription>This page asks the backend's health endpoint whether the API is up.</CardDescription>
        </CardHeader>

        <CardContent>
          <div aria-live="polite">
            {check.state === "checking" && (
              <p className="flex items-center gap-2 text-sm text-muted-foreground">
                <LoaderCircleIcon className="size-4 animate-spin" aria-hidden />
                Checking the API…
              </p>
            )}
            {check.state === "connected" && (
              <p className="flex items-center gap-2 text-sm font-medium text-green-700">
                <CircleCheckIcon className="size-4" aria-hidden />
                API connected
                <span className="font-normal text-muted-foreground">({check.ms} ms)</span>
              </p>
            )}
          </div>
          {check.state === "failed" && (
            <Alert variant="destructive">
              <ServerCrashIcon />
              <AlertTitle>API not reachable</AlertTitle>
              <AlertDescription>
                <p>{check.message}</p>
                <p>
                  {check.status === 0 ? "No response." : `HTTP ${check.status}.`} Is the backend running? In{" "}
                  <code>backend</code>, run <code>uvicorn app.main:app --reload</code>.
                </p>
              </AlertDescription>
            </Alert>
          )}
        </CardContent>

        <CardFooter className="justify-between gap-2">
          <Button variant="outline" size="sm" onClick={checkAgain} disabled={check.state === "checking"}>
            <RotateCwIcon />
            Check again
          </Button>
          {/* A plain link, not a router Link: /api/docs is served by FastAPI, through the proxy. */}
          <a
            href="/api/docs"
            target="_blank"
            rel="noreferrer"
            className={buttonVariants({ variant: "link", size: "sm" })}
          >
            API docs
            <ExternalLinkIcon />
          </a>
        </CardFooter>
      </Card>
    </main>
  )
}
