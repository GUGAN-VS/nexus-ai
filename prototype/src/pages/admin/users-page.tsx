import { useState } from "react"
import type { ReactNode } from "react"
import {
  EllipsisIcon,
  KeyRoundIcon,
  SearchIcon,
  SearchXIcon,
  ShieldCheckIcon,
  UserCheckIcon,
  UserIcon,
  UserPlusIcon,
  UserXIcon,
} from "lucide-react"
import { toast } from "sonner"
import { EmptyState } from "@/components/empty-state"
import { Page, PageHeader } from "@/components/page-header"
import { ServerErrorState, TableSkeleton } from "@/components/page-states"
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
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { useStore } from "@/lib/prototype-store"
import { useDialogTarget } from "@/lib/use-dialog-target"
import { useSimulatedLoading } from "@/lib/use-simulated-loading"
import { initials } from "@/lib/format"
import type { User } from "@/mocks/data"
import { CreateUserDialog } from "./create-user-dialog"
import { ResetPasswordDialog } from "./reset-password-dialog"

export function UsersPage() {
  const { users, me, demo, updateUser } = useStore()
  const loading = useSimulatedLoading()
  const [query, setQuery] = useState("")
  const [createOpen, setCreateOpen] = useState(false)
  const [createKey, setCreateKey] = useState(0)
  const reset = useDialogTarget<User>()
  const deactivate = useDialogTarget<User>()
  const roleChange = useDialogTarget<User>()

  const activeAdmins = users.filter((u) => u.role === "admin" && u.active).length
  // ADM-06: Admins can't deactivate or demote themselves, or the last active Admin
  const blockedReason = (u: User): string | null => {
    if (u.id === me.id) return "This is you. You can't change your own role or deactivate yourself. Ask another Admin."
    if (u.role === "admin" && u.active && activeAdmins === 1) return "This is the last active Admin. Make someone else an Admin first."
    return null
  }

  const q = query.trim().toLowerCase()
  const rows = users.filter((u) => u.name.toLowerCase().includes(q) || u.email.toLowerCase().includes(q))

  const openCreate = () => {
    setCreateKey((k) => k + 1)
    setCreateOpen(true)
  }

  const reactivate = (u: User) => {
    updateUser(u.id, { active: true })
    toast.success(`${u.name} is active again`, { description: "They can sign in now." })
  }

  const confirmDeactivate = () => {
    const u = deactivate.target
    if (!u) return
    updateUser(u.id, { active: false })
    deactivate.setOpen(false)
    toast.success(`${u.name} is deactivated`, { description: "They've been signed out. Their documents and shares are kept." })
  }

  const confirmRoleChange = () => {
    const u = roleChange.target
    if (!u) return
    const role = u.role === "admin" ? "user" : "admin"
    updateUser(u.id, { role })
    roleChange.setOpen(false)
    toast.success(role === "admin" ? `${u.name} is now an Admin` : `${u.name} is now a User`)
  }

  let body: ReactNode
  if (demo.serverError) {
    body = <ServerErrorState what="users" />
  } else if (loading) {
    body = <TableSkeleton rows={6} />
  } else if (rows.length === 0) {
    body = (
      <EmptyState
        icon={SearchXIcon}
        title="No users match"
        description={`Nobody's name or email contains "${query.trim()}".`}
        action={
          <Button variant="outline" onClick={() => setQuery("")}>
            Clear search
          </Button>
        }
      />
    )
  } else {
    body = (
      <div className="rounded-xl border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="pl-4">User</TableHead>
              <TableHead>Role</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Last sign-in</TableHead>
              <TableHead className="w-12 pr-4">
                <span className="sr-only">Actions</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((u) => {
              const blocked = blockedReason(u)
              return (
                <TableRow key={u.id}>
                  <TableCell className="pl-4">
                    <div className="flex items-center gap-2.5">
                      <Avatar size="sm">
                        <AvatarFallback>{initials(u.name)}</AvatarFallback>
                      </Avatar>
                      <div className="min-w-0">
                        <p className="font-medium">
                          {u.name}
                          {u.id === me.id && <span className="font-normal text-muted-foreground"> (you)</span>}
                        </p>
                        <p className="text-xs text-muted-foreground">{u.email}</p>
                      </div>
                    </div>
                  </TableCell>
                  <TableCell>
                    {u.role === "admin" ? (
                      <span className="inline-flex items-center gap-1.5">
                        <ShieldCheckIcon className="size-4 text-foreground/70" aria-hidden />
                        Admin
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1.5">
                        <UserIcon className="size-4 text-foreground/70" aria-hidden />
                        User
                      </span>
                    )}
                  </TableCell>
                  <TableCell>
                    {u.active ? (
                      <Badge variant="outline" className="border-green-200 bg-green-50 text-green-700">
                        Active
                      </Badge>
                    ) : (
                      <Badge variant="outline" className="border-zinc-200 bg-zinc-100 text-zinc-700">
                        Deactivated
                      </Badge>
                    )}
                  </TableCell>
                  <TableCell>{u.lastSignIn ?? <span className="text-muted-foreground">Never</span>}</TableCell>
                  <TableCell className="pr-4">
                    <DropdownMenu>
                      <DropdownMenuTrigger render={<Button variant="ghost" size="icon-sm" aria-label={`Actions for ${u.name}`} />}>
                        <EllipsisIcon />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end" className="w-60">
                        <DropdownMenuItem disabled={u.id === me.id} onClick={() => reset.show(u)}>
                          <KeyRoundIcon />
                          Reset password…
                        </DropdownMenuItem>
                        <DropdownMenuItem disabled={Boolean(blocked)} onClick={() => roleChange.show(u)}>
                          {u.role === "admin" ? <UserIcon /> : <ShieldCheckIcon />}
                          {u.role === "admin" ? "Change to User…" : "Make Admin…"}
                        </DropdownMenuItem>
                        {u.active ? (
                          <DropdownMenuItem variant="destructive" disabled={Boolean(blocked)} onClick={() => deactivate.show(u)}>
                            <UserXIcon />
                            Deactivate…
                          </DropdownMenuItem>
                        ) : (
                          <DropdownMenuItem onClick={() => reactivate(u)}>
                            <UserCheckIcon />
                            Reactivate
                          </DropdownMenuItem>
                        )}
                        {blocked && (
                          <>
                            <DropdownMenuSeparator />
                            <DropdownMenuGroup>
                              <DropdownMenuLabel className="font-normal text-foreground/70">{blocked}</DropdownMenuLabel>
                            </DropdownMenuGroup>
                          </>
                        )}
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </div>
    )
  }

  const deactivateTarget = deactivate.target
  const roleTarget = roleChange.target

  return (
    <Page>
      <PageHeader
        title="Users"
        description="Create accounts and control who can sign in. Accounts are deactivated, never deleted."
        actions={
          <Button onClick={openCreate}>
            <UserPlusIcon />
            Create user
          </Button>
        }
      />

      <div className="relative w-full max-w-xs">
        <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-foreground/50" aria-hidden />
        <Input aria-label="Search users" placeholder="Search by name or email" value={query} onChange={(e) => setQuery(e.target.value)} className="pl-8" />
      </div>

      {body}

      <CreateUserDialog key={`create-${createKey}`} open={createOpen} onOpenChange={setCreateOpen} />
      <ResetPasswordDialog key={`reset-${reset.key}`} user={reset.target} open={reset.open} onOpenChange={reset.setOpen} />

      <AlertDialog open={deactivate.open} onOpenChange={deactivate.setOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Deactivate {deactivateTarget?.name}?</AlertDialogTitle>
            <AlertDialogDescription>
              They're signed out right away and can't sign in until an Admin reactivates them. Their documents, shares and chats are kept.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={confirmDeactivate}>
              Deactivate
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog open={roleChange.open} onOpenChange={roleChange.setOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {roleTarget?.role === "admin" ? `Change ${roleTarget.name} to User?` : `Make ${roleTarget?.name} an Admin?`}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {roleTarget?.role === "admin"
                ? "They'll lose access to users, settings, and documents that aren't theirs or shared with them."
                : "Admins can create and deactivate users, change settings, and see every document. They still can't read other people's chats."}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={confirmRoleChange}>
              {roleTarget?.role === "admin" ? "Change to User" : "Make Admin"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Page>
  )
}
