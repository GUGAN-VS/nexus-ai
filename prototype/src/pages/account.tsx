import { useState } from "react"
import type { FormEvent } from "react"
import { LoaderCircleIcon } from "lucide-react"
import { toast } from "sonner"
import { Field, describedBy } from "@/components/form-bits"
import { Page, PageHeader } from "@/components/page-header"
import { ServerErrorState } from "@/components/page-states"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { useStore } from "@/lib/prototype-store"
import { useSimulatedLoading } from "@/lib/use-simulated-loading"
import { MIN_PASSWORD_LENGTH, confirmError, newPasswordError } from "@/lib/validation"

function ChangePasswordCard() {
  const [current, setCurrent] = useState("")
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [errors, setErrors] = useState<{ current?: string | null; password?: string | null; confirm?: string | null }>({})
  const [saving, setSaving] = useState(false)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    let passwordProblem = newPasswordError(password)
    if (!passwordProblem && password === current) passwordProblem = "Choose a password different from your current one."
    const next = {
      current: current ? null : "Enter your current password.",
      password: passwordProblem,
      confirm: confirmError(password, confirm),
    }
    setErrors(next)
    if (next.current || next.password || next.confirm) return
    setSaving(true)
    window.setTimeout(() => {
      setSaving(false)
      setCurrent("")
      setPassword("")
      setConfirm("")
      toast.success("Password changed", { description: "Use your new password next time you sign in." })
    }, 700)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Change password</CardTitle>
        <CardDescription>You stay signed in on this device after changing it.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} noValidate className="grid max-w-sm gap-4">
          <Field id="current-password" label="Current password" error={errors.current}>
            <Input
              id="current-password"
              type="password"
              autoComplete="current-password"
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
              aria-invalid={Boolean(errors.current)}
              aria-describedby={describedBy("current-password")}
            />
          </Field>
          <Field id="account-new-password" label="New password" error={errors.password} hint={`At least ${MIN_PASSWORD_LENGTH} characters.`}>
            <Input
              id="account-new-password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={Boolean(errors.password)}
              aria-describedby={describedBy("account-new-password")}
            />
          </Field>
          <Field id="account-confirm-password" label="Confirm new password" error={errors.confirm}>
            <Input
              id="account-confirm-password"
              type="password"
              autoComplete="new-password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              aria-invalid={Boolean(errors.confirm)}
              aria-describedby={describedBy("account-confirm-password")}
            />
          </Field>
          <div>
            <Button type="submit" disabled={saving}>
              {saving && <LoaderCircleIcon className="animate-spin" />}
              {saving ? "Saving…" : "Change password"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

export function AccountPage() {
  const { me, demo } = useStore()
  const loading = useSimulatedLoading()

  return (
    <Page>
      <PageHeader title="Your account" description="Your profile and password." />
      {demo.serverError ? (
        <ServerErrorState what="your account" />
      ) : loading ? (
        <div className="grid gap-4" aria-busy="true" aria-label="Loading">
          <Skeleton className="h-36 rounded-xl" />
          <Skeleton className="h-72 rounded-xl" />
        </div>
      ) : (
        <div className="grid gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Profile</CardTitle>
              <CardDescription>Your name, email and role are set by an Admin.</CardDescription>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-3 text-sm sm:grid-cols-[8rem_1fr]">
                <dt className="text-muted-foreground">Name</dt>
                <dd className="font-medium">{me.name}</dd>
                <dt className="text-muted-foreground">Email</dt>
                <dd className="font-medium">{me.email}</dd>
                <dt className="text-muted-foreground">Role</dt>
                <dd className="font-medium">{me.role === "admin" ? "Admin" : "User"}</dd>
              </dl>
            </CardContent>
          </Card>
          <ChangePasswordCard />
        </div>
      )}
    </Page>
  )
}
