import { useState } from "react"
import type { FormEvent } from "react"
import { Link, useNavigate } from "react-router"
import { EllipsisIcon, LoaderCircleIcon, PencilIcon, SquarePenIcon, Trash2Icon } from "lucide-react"
import { toast } from "sonner"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { useChat } from "@/lib/chat-store"
import { useDialogTarget } from "@/lib/use-dialog-target"
import { cn } from "@/lib/utils"
import type { Conversation } from "@/mocks/data"

/** HIS-02, HIS-05, HIS-06: newest first, rename, delete */
export function ConversationList({
  activeId,
  loading,
  onNavigate,
}: {
  activeId?: string
  loading: boolean
  onNavigate?: () => void
}) {
  const chat = useChat()
  const navigate = useNavigate()
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [renameText, setRenameText] = useState("")
  const del = useDialogTarget<Conversation>()

  const startRename = (c: Conversation) => {
    setRenamingId(c.id)
    setRenameText(c.title)
  }

  const saveRename = (e?: FormEvent) => {
    e?.preventDefault()
    const title = renameText.trim()
    if (renamingId && title) chat.rename(renamingId, title)
    setRenamingId(null)
  }

  const confirmDelete = () => {
    const target = del.target
    if (!target) return
    chat.remove(target.id)
    del.setOpen(false)
    toast.success("Chat deleted")
    if (target.id === activeId) navigate("/chat")
  }

  return (
    <div className="flex h-full flex-col">
      <div className="p-3">
        <Button
          variant="outline"
          className="w-full justify-start"
          onClick={() => {
            navigate("/chat")
            onNavigate?.()
          }}
        >
          <SquarePenIcon />
          New chat
        </Button>
      </div>
      <p className="px-4 pb-1 text-xs font-medium text-muted-foreground">History</p>
      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {loading ? (
          <div className="grid gap-2 p-2" aria-busy="true" aria-label="Loading">
            {Array.from({ length: 5 }, (_, i) => (
              <Skeleton key={i} className="h-9" />
            ))}
          </div>
        ) : chat.conversations.length === 0 ? (
          <p className="px-2 py-6 text-center text-sm text-muted-foreground">
            No chats yet. Your conversations are saved here, and only you can see them.
          </p>
        ) : (
          <ul className="grid gap-0.5">
            {chat.conversations.map((c) => {
              const active = c.id === activeId
              const phase = chat.phases[c.id]
              if (renamingId === c.id) {
                return (
                  <li key={c.id}>
                    <form onSubmit={saveRename} className="px-1 py-0.5">
                      <Input
                        autoFocus
                        aria-label="Chat name"
                        value={renameText}
                        maxLength={80}
                        onChange={(e) => setRenameText(e.target.value)}
                        onBlur={() => saveRename()}
                        onKeyDown={(e) => {
                          if (e.key === "Escape") setRenamingId(null)
                        }}
                      />
                    </form>
                  </li>
                )
              }
              return (
                <li key={c.id} className={cn("flex items-center rounded-lg hover:bg-muted/60", active && "bg-muted hover:bg-muted")}>
                  <Link
                    to={`/chat/${c.id}`}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className="min-w-0 flex-1 rounded-lg px-2 py-1.5 outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    <span className="block truncate text-sm font-medium">{c.title}</span>
                    <span className="flex items-center gap-1 text-xs text-foreground/65">
                      {phase && <LoaderCircleIcon className="size-3 animate-spin" aria-hidden />}
                      {phase ? "Answering…" : c.updatedAt}
                    </span>
                  </Link>
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      render={
                        <Button variant="ghost" size="icon-xs" className="mr-1 text-foreground/60" aria-label={`Options for "${c.title}"`} />
                      }
                    >
                      <EllipsisIcon />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end" className="w-36">
                      <DropdownMenuItem onClick={() => startRename(c)}>
                        <PencilIcon />
                        Rename
                      </DropdownMenuItem>
                      <DropdownMenuItem variant="destructive" onClick={() => del.show(c)}>
                        <Trash2Icon />
                        Delete…
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </li>
              )
            })}
          </ul>
        )}
      </div>

      <AlertDialog open={del.open} onOpenChange={del.setOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this chat?</AlertDialogTitle>
            <AlertDialogDescription>
              "{del.target?.title}" and all its messages will be deleted. Your documents aren't affected. This can't be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={confirmDelete}>
              Delete chat
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
