import { useState } from "react"
import { CopyIcon, KeyRoundIcon } from "lucide-react"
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
import { useStore } from "@/lib/prototype-store"
import { generatePassword } from "@/lib/format"
import type { User } from "@/mocks/data"
import { copyText } from "./create-user-dialog"

/** ADM-05: confirm, then show the new temporary password once. Mount with a fresh `key` each time it opens. */
export function ResetPasswordDialog({
  user,
  open,
  onOpenChange,
}: {
  user: User | null
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { logAction } = useStore()
  const [password, setPassword] = useState<string | null>(null)
  if (!user) return null

  const reset = () => {
    setPassword(generatePassword())
    logAction(`Reset the password for ${user.name}`)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        {password === null ? (
          <>
            <DialogHeader>
              <DialogTitle>Reset password for {user.name}?</DialogTitle>
              <DialogDescription>
                This creates a new temporary password. Their current password stops working, and they'll choose a new one at their next
                sign-in.
              </DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
              <Button onClick={reset}>
                <KeyRoundIcon />
                Reset password
              </Button>
            </DialogFooter>
          </>
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>New temporary password</DialogTitle>
              <DialogDescription>
                Give this to {user.name} in person or through a private channel. It won't be shown again.
              </DialogDescription>
            </DialogHeader>
            <div className="flex items-center gap-2">
              <code className="flex-1 rounded-lg border bg-muted/50 px-3 py-2 font-mono text-base tracking-wide">{password}</code>
              <Button variant="outline" onClick={() => copyText(password, "Password")}>
                <CopyIcon />
                Copy
              </Button>
            </div>
            <DialogFooter>
              <DialogClose render={<Button />}>Done</DialogClose>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}
