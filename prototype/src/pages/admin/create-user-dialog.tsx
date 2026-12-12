import { useState } from "react"
import type { FormEvent } from "react"
import { CopyIcon, RefreshCwIcon } from "lucide-react"
import { toast } from "sonner"
import { Field, Segmented, describedBy } from "@/components/form-bits"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useStore } from "@/lib/prototype-store"
import { generatePassword } from "@/lib/format"
import { emailError } from "@/lib/validation"
import type { Role } from "@/mocks/data"

export function copyText(text: string, what: string) {
  navigator.clipboard
    .writeText(text)
    .then(() => toast.success(`${what} copied`))
    .catch(() => toast.error(`Couldn't copy the ${what.toLowerCase()}`, { description: "Select it and copy it by hand." }))
}

/** ADM-01. Mount with a fresh `key` each time it opens. */
export function CreateUserDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const { users, createUser } = useStore()
  const [name, setName] = useState("")
  const [email, setEmail] = useState("")
  const [role, setRole] = useState<Role>("user")
  const [password, setPassword] = useState(() => generatePassword())
  const [errors, setErrors] = useState<{ name?: string | null; email?: string | null }>({})

  const submit = (e: FormEvent) => {
    e.preventDefault()
    let emailProblem = emailError(email)
    if (!emailProblem && users.some((u) => u.email.toLowerCase() === email.trim().toLowerCase())) {
      emailProblem = "An account with this email already exists."
    }
    const next = { name: name.trim() ? null : "Enter the person's full name.", email: emailProblem }
    setErrors(next)
    if (next.name || next.email) return

    createUser({ name: name.trim(), email: email.trim(), role })
    toast.success(`Account created for ${name.trim()}`, {
      description: "Give them the temporary password privately. They'll choose their own when they first sign in.",
    })
    onOpenChange(false)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={submit} noValidate className="grid gap-4">
          <DialogHeader>
            <DialogTitle>Create user</DialogTitle>
            <DialogDescription>Only Admins can create accounts. There is no public sign-up.</DialogDescription>
          </DialogHeader>

          <Field id="new-user-name" label="Full name" error={errors.name}>
            <Input
              id="new-user-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              aria-invalid={Boolean(errors.name)}
              aria-describedby={describedBy("new-user-name")}
            />
          </Field>
          <Field id="new-user-email" label="Email" error={errors.email}>
            <Input
              id="new-user-email"
              type="email"
              placeholder="name@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={Boolean(errors.email)}
              aria-describedby={describedBy("new-user-email")}
            />
          </Field>
          <div className="grid gap-1.5">
            <p className="text-sm font-medium">Role</p>
            <Segmented<Role>
              label="Role"
              value={role}
              onChange={setRole}
              options={[
                { value: "user", label: "User" },
                { value: "admin", label: "Admin" },
              ]}
              className="w-full"
            />
            <p className="text-xs text-muted-foreground">
              {role === "admin"
                ? "Admins manage users and settings, and see every document."
                : "Users work with their own documents and ones shared with them."}
            </p>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="new-user-password">Temporary password</Label>
            <div className="flex gap-2">
              <Input id="new-user-password" readOnly value={password} className="font-mono" aria-describedby="new-user-password-help" />
              <Button type="button" variant="outline" size="icon" aria-label="Copy password" onClick={() => copyText(password, "Password")}>
                <CopyIcon />
              </Button>
              <Button type="button" variant="outline" size="icon" aria-label="Generate a different password" onClick={() => setPassword(generatePassword())}>
                <RefreshCwIcon />
              </Button>
            </div>
            <p id="new-user-password-help" className="text-xs text-muted-foreground">
              They must replace it with their own password when they first sign in.
            </p>
          </div>

          <DialogFooter>
            <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
            <Button type="submit">Create account</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
