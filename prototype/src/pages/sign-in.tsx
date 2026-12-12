import { useState } from "react"
import type { FormEvent, ReactNode } from "react"
import { Navigate, useLocation, useNavigate } from "react-router"
import { CircleAlertIcon, LoaderCircleIcon, LockIcon, UserXIcon } from "lucide-react"
import { toast } from "sonner"
import { Field, describedBy } from "@/components/form-bits"
import { NexusLogo } from "@/components/nexus-logo"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { useStore } from "@/lib/prototype-store"
import type { SignInResult } from "@/lib/prototype-store"
import { MIN_PASSWORD_LENGTH, confirmError, emailError, newPasswordError } from "@/lib/validation"

function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col items-center justify-center gap-6 bg-muted/40 p-4">
      <NexusLogo className="text-lg" />
      <Card className="w-full max-w-sm">{children}</Card>
      <p className="max-w-sm text-center text-xs text-muted-foreground">
        Your documents stay on this server. Answers are written by a local AI model.
      </p>
    </div>
  )
}

const failureMessages: Partial<Record<SignInResult, { icon: ReactNode; title: string; description: string }>> = {
  "wrong-password": {
    icon: <CircleAlertIcon />,
    title: "Email or password is incorrect",
    description: "Check both and try again. After 5 failed attempts in a row, sign-in is blocked for 15 minutes.",
  },
  locked: {
    icon: <LockIcon />,
    title: "Sign-in is blocked for now",
    description: "There were 5 failed attempts in a row. Try again in 15 minutes, or ask your Admin to reset your password.",
  },
  deactivated: {
    icon: <UserXIcon />,
    title: "Your account is deactivated",
    description: "You can't sign in until an Admin reactivates your account. Contact your Admin.",
  },
}

function SignInForm() {
  const { demo, setSession } = useStore()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? "/"

  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [errors, setErrors] = useState<{ email?: string | null; password?: string | null }>({})
  const [failure, setFailure] = useState<SignInResult | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [showForgot, setShowForgot] = useState(false)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const next = { email: emailError(email), password: password ? null : "Enter your password." }
    setErrors(next)
    if (next.email || next.password) return

    setFailure(null)
    setSubmitting(true)
    // The demo panel decides what the "server" answers
    window.setTimeout(() => {
      setSubmitting(false)
      const result = demo.signInResult
      if (result === "success") {
        setSession("signed-in")
        navigate(from, { replace: true })
      } else if (result === "first-sign-in") {
        setSession("change-password")
      } else {
        setFailure(result)
        setPassword("")
      }
    }, 700)
  }

  const message = failure ? failureMessages[failure] : undefined

  return (
    <>
      <CardHeader>
        <CardTitle>Sign in</CardTitle>
        <CardDescription>Use the email and password your Admin gave you.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} noValidate className="grid gap-4">
          {message && (
            <Alert variant="destructive" role="alert">
              {message.icon}
              <AlertTitle>{message.title}</AlertTitle>
              <AlertDescription>{message.description}</AlertDescription>
            </Alert>
          )}
          <Field id="email" label="Email" error={errors.email}>
            <Input
              id="email"
              type="email"
              autoComplete="username"
              placeholder="name@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={Boolean(errors.email)}
              aria-describedby={describedBy("email")}
            />
          </Field>
          <Field id="password" label="Password" error={errors.password}>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={Boolean(errors.password)}
              aria-describedby={describedBy("password")}
            />
          </Field>
          <Button type="submit" size="lg" disabled={submitting}>
            {submitting && <LoaderCircleIcon className="animate-spin" />}
            {submitting ? "Signing in…" : "Sign in"}
          </Button>
          <div className="text-center text-sm">
            <button
              type="button"
              className="text-foreground/80 underline-offset-4 hover:underline"
              aria-expanded={showForgot}
              onClick={() => setShowForgot((v) => !v)}
            >
              Forgot your password?
            </button>
            {showForgot && (
              <p className="mt-2 text-muted-foreground">
                Ask your Admin to reset it. They'll give you a temporary password to sign in with.
              </p>
            )}
          </div>
        </form>
      </CardContent>
    </>
  )
}

/** AUTH-08: a temporary password must be replaced before using the app */
function ChangeTemporaryPassword() {
  const { setSession } = useStore()
  const navigate = useNavigate()
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [errors, setErrors] = useState<{ password?: string | null; confirm?: string | null }>({})
  const [saving, setSaving] = useState(false)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const next = { password: newPasswordError(password), confirm: confirmError(password, confirm) }
    setErrors(next)
    if (next.password || next.confirm) return
    setSaving(true)
    window.setTimeout(() => {
      setSession("signed-in")
      toast.success("Password updated", { description: "Use your new password next time you sign in." })
      navigate("/", { replace: true })
    }, 700)
  }

  return (
    <>
      <CardHeader>
        <CardTitle>Choose a new password</CardTitle>
        <CardDescription>You signed in with a temporary password. Choose your own to continue.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} noValidate className="grid gap-4">
          <Field id="new-password" label="New password" error={errors.password} hint={`At least ${MIN_PASSWORD_LENGTH} characters.`}>
            <Input
              id="new-password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={Boolean(errors.password)}
              aria-describedby={describedBy("new-password")}
            />
          </Field>
          <Field id="confirm-password" label="Confirm new password" error={errors.confirm}>
            <Input
              id="confirm-password"
              type="password"
              autoComplete="new-password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              aria-invalid={Boolean(errors.confirm)}
              aria-describedby={describedBy("confirm-password")}
            />
          </Field>
          <Button type="submit" size="lg" disabled={saving}>
            {saving && <LoaderCircleIcon className="animate-spin" />}
            {saving ? "Saving…" : "Save and continue"}
          </Button>
          <Button type="button" variant="ghost" onClick={() => setSession("signed-out")}>
            Sign out
          </Button>
        </form>
      </CardContent>
    </>
  )
}

export function SignInPage() {
  const { session } = useStore()
  if (session === "signed-in") return <Navigate to="/" replace />
  return <AuthLayout>{session === "change-password" ? <ChangeTemporaryPassword /> : <SignInForm />}</AuthLayout>
}
