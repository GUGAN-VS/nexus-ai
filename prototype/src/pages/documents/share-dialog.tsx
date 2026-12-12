import { useState } from "react"
import { EyeIcon, SearchIcon, UserPlusIcon } from "lucide-react"
import { toast } from "sonner"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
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
import { useStore } from "@/lib/prototype-store"
import { initials } from "@/lib/format"
import type { Doc, User } from "@/mocks/data"

function Person({ user, note }: { user: User; note?: string }) {
  return (
    <div className="flex min-w-0 items-center gap-2">
      <Avatar size="sm">
        <AvatarFallback>{initials(user.name)}</AvatarFallback>
      </Avatar>
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">
          {user.name}
          {note && <span className="font-normal text-muted-foreground"> · {note}</span>}
        </p>
        <p className="truncate text-xs text-muted-foreground">{user.email}</p>
      </div>
    </div>
  )
}

/** SHR-01..05. Mount with a fresh `key` each time it opens. */
export function ShareDialog({
  doc,
  open,
  onOpenChange,
}: {
  doc: Doc | null
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { users, me, setSharing } = useStore()
  const [draft, setDraft] = useState<string[]>(doc?.sharedWith ?? [])
  const [query, setQuery] = useState("")

  if (!doc) return null

  const owner = users.find((u) => u.id === doc.ownerId)
  const q = query.trim().toLowerCase()
  // SHR-05: only active users can be picked
  const candidates = users.filter(
    (u) =>
      u.active &&
      u.id !== doc.ownerId &&
      !draft.includes(u.id) &&
      (u.name.toLowerCase().includes(q) || u.email.toLowerCase().includes(q)),
  )
  const viewers = draft.map((id) => users.find((u) => u.id === id)).filter((u): u is User => Boolean(u))
  const added = draft.filter((id) => !doc.sharedWith.includes(id)).length
  const removed = doc.sharedWith.filter((id) => !draft.includes(id)).length
  const changed = added > 0 || removed > 0

  const save = () => {
    setSharing(doc.id, draft)
    const parts = [added && `${added} added`, removed && `${removed} removed`].filter(Boolean).join(", ")
    toast.success("Sharing updated", { description: `${parts}. Changes apply right away, including in chat.` })
    onOpenChange(false)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Share document</DialogTitle>
          <DialogDescription className="truncate">{doc.name}</DialogDescription>
        </DialogHeader>

        <Alert>
          <EyeIcon />
          <AlertDescription>
            People you add can see this document and ask questions about it. They can't share, reprocess or delete it.
          </AlertDescription>
        </Alert>

        <div className="grid gap-2">
          <div className="relative">
            <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-foreground/50" aria-hidden />
            <Input
              aria-label="Find people by name or email"
              placeholder="Add people by name or email"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="pl-8"
            />
          </div>
          {q && (
            <ul className="grid max-h-40 gap-0.5 overflow-y-auto rounded-lg border p-1" aria-label="Matching people">
              {candidates.length === 0 ? (
                <li className="px-2 py-3 text-center text-sm text-muted-foreground">
                  No active users match "{query.trim()}". Deactivated users can't be added.
                </li>
              ) : (
                candidates.slice(0, 6).map((u) => (
                  <li key={u.id} className="flex items-center justify-between gap-2 rounded-md px-1.5 py-1 hover:bg-muted/60">
                    <Person user={u} />
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setDraft((d) => [...d, u.id])
                        setQuery("")
                      }}
                    >
                      <UserPlusIcon />
                      Add
                    </Button>
                  </li>
                ))
              )}
            </ul>
          )}
        </div>

        <div className="grid gap-2">
          <p className="text-sm font-medium">People with access</p>
          <ul className="grid gap-2">
            {owner && (
              <li className="flex items-center justify-between gap-2">
                <Person user={owner} note={owner.id === me.id ? "you" : undefined} />
                <span className="text-xs text-muted-foreground">Owner</span>
              </li>
            )}
            {viewers.map((u) => (
              <li key={u.id} className="flex items-center justify-between gap-2">
                <Person user={u} note={u.id === me.id ? "you" : undefined} />
                <div className="flex items-center gap-2">
                  {!u.active && <Badge variant="outline">Deactivated</Badge>}
                  <Button size="sm" variant="ghost" onClick={() => setDraft((d) => d.filter((id) => id !== u.id))}>
                    Remove
                  </Button>
                </div>
              </li>
            ))}
          </ul>
          {viewers.length === 0 && <p className="text-sm text-muted-foreground">Not shared with anyone yet.</p>}
        </div>

        <DialogFooter>
          <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
          <Button onClick={save} disabled={!changed}>
            Save changes
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
