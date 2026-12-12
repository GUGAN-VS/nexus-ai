import { useState } from "react"
import type { FormEvent } from "react"
import { toast } from "sonner"
import { Field, describedBy } from "@/components/form-bits"
import { Page, PageHeader } from "@/components/page-header"
import { ServerErrorState } from "@/components/page-states"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { useStore } from "@/lib/prototype-store"
import { useSimulatedLoading } from "@/lib/use-simulated-loading"

function UploadLimitCard() {
  const { maxUploadMb, setMaxUploadMb } = useStore()
  const [value, setValue] = useState(String(maxUploadMb))
  const [error, setError] = useState<string | null>(null)

  const save = (e: FormEvent) => {
    e.preventDefault()
    const mb = Number(value)
    if (value.trim() === "" || !Number.isInteger(mb) || mb < 1 || mb > 50) {
      setError("Enter a whole number from 1 to 50.")
      return
    }
    setError(null)
    setMaxUploadMb(mb)
    toast.success("Upload limit saved", { description: `New uploads can be up to ${mb} MB. Documents already uploaded aren't affected.` })
  }

  const unchanged = value.trim() === String(maxUploadMb)

  return (
    <Card>
      <CardHeader>
        <CardTitle>Uploads</CardTitle>
        <CardDescription>The largest file anyone can upload.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={save} noValidate className="flex flex-wrap items-start gap-3">
          <div className="w-48">
            <Field id="max-upload" label="Maximum file size (MB)" error={error} hint="From 1 to 50 MB. Applies to new uploads only.">
              <Input
                id="max-upload"
                type="number"
                inputMode="numeric"
                min={1}
                max={50}
                value={value}
                onChange={(e) => setValue(e.target.value)}
                aria-invalid={Boolean(error)}
                aria-describedby={describedBy("max-upload")}
              />
            </Field>
          </div>
          <Button type="submit" className="mt-6" disabled={unchanged}>
            Save
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

export function SettingsPage() {
  const { audit, demo } = useStore()
  const loading = useSimulatedLoading()

  return (
    <Page>
      <PageHeader title="Settings" description="Server-wide settings and a record of Admin actions." />
      {demo.serverError ? (
        <ServerErrorState what="settings" />
      ) : loading ? (
        <div className="grid gap-4" aria-busy="true" aria-label="Loading">
          <Skeleton className="h-40 rounded-xl" />
          <Skeleton className="h-64 rounded-xl" />
        </div>
      ) : (
        <div className="grid gap-4">
          <UploadLimitCard />

          <Card>
            <CardHeader>
              <CardTitle>Recent Admin activity</CardTitle>
              <CardDescription>Who did what, and when (ADM-08).</CardDescription>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>When</TableHead>
                    <TableHead>Admin</TableHead>
                    <TableHead>Action</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {audit.slice(0, 10).map((entry) => (
                    <TableRow key={entry.id}>
                      <TableCell className="whitespace-nowrap">{entry.at}</TableCell>
                      <TableCell className="whitespace-nowrap">{entry.actor}</TableCell>
                      <TableCell className="whitespace-normal">{entry.action}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>About this server</CardTitle>
              <CardDescription>Read-only. Changed by whoever installs Nexus AI.</CardDescription>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-2 text-sm sm:grid-cols-[12rem_1fr]">
                <dt className="text-muted-foreground">Language model</dt>
                <dd>llama3.2:3b, running locally through Ollama</dd>
                <dt className="text-muted-foreground">Embedding model</dt>
                <dd>all-MiniLM-L6-v2</dd>
                <dt className="text-muted-foreground">Sessions expire after</dt>
                <dd>8 hours</dd>
                <dt className="text-muted-foreground">Version</dt>
                <dd>0.1.0 (prototype)</dd>
              </dl>
            </CardContent>
          </Card>
        </div>
      )}
    </Page>
  )
}
