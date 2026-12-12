import { useState } from "react"
import type { ReactNode } from "react"
import { NavLink, Outlet, useNavigate } from "react-router"
import {
  ChevronsUpDownIcon,
  FileTextIcon,
  LayoutDashboardIcon,
  LogOutIcon,
  MenuIcon,
  MessageSquareIcon,
  SettingsIcon,
  UserIcon,
  UsersIcon,
} from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { NexusLogo } from "@/components/nexus-logo"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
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
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet"
import { useStore } from "@/lib/prototype-store"
import { initials } from "@/lib/format"
import { cn } from "@/lib/utils"

type NavEntry = { to: string; label: string; icon: LucideIcon; end?: boolean }

const mainNav: NavEntry[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboardIcon, end: true },
  { to: "/documents", label: "Documents", icon: FileTextIcon },
  { to: "/chat", label: "Chat", icon: MessageSquareIcon },
]

const adminNav: NavEntry[] = [
  { to: "/admin/users", label: "Users", icon: UsersIcon },
  { to: "/admin/settings", label: "Settings", icon: SettingsIcon },
]

function SideLink({ entry, onNavigate }: { entry: NavEntry; onNavigate?: () => void }) {
  const Icon = entry.icon
  return (
    <NavLink
      to={entry.to}
      end={entry.end}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          "flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm font-medium text-foreground/75 outline-none hover:bg-muted hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50",
          isActive && "bg-muted text-foreground",
        )
      }
    >
      <Icon className="size-4" aria-hidden />
      {entry.label}
    </NavLink>
  )
}

function NavItems({ onNavigate }: { onNavigate?: () => void }) {
  const { me } = useStore()
  return (
    <nav aria-label="Main" className="flex flex-col gap-1">
      {mainNav.map((entry) => (
        <SideLink key={entry.to} entry={entry} onNavigate={onNavigate} />
      ))}
      {me.role === "admin" && (
        <>
          <p className="mt-5 px-2 pb-1 text-xs font-medium text-muted-foreground">Admin</p>
          {adminNav.map((entry) => (
            <SideLink key={entry.to} entry={entry} onNavigate={onNavigate} />
          ))}
        </>
      )}
    </nav>
  )
}

function UserMenu() {
  const { me, setSession } = useStore()
  const navigate = useNavigate()

  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button variant="ghost" className="h-auto w-full justify-start gap-2 px-2 py-1.5" />}>
        <Avatar size="sm">
          <AvatarFallback>{initials(me.name)}</AvatarFallback>
        </Avatar>
        <span className="flex min-w-0 flex-1 flex-col items-start text-left">
          <span className="w-full truncate text-sm font-medium">{me.name}</span>
          <span className="text-xs font-normal text-muted-foreground">{me.role === "admin" ? "Admin" : "User"}</span>
        </span>
        <ChevronsUpDownIcon className="text-foreground/60" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent side="top" align="start">
        <DropdownMenuGroup>
          <DropdownMenuLabel className="truncate">{me.email}</DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={() => navigate("/account")}>
          <UserIcon />
          Your account
        </DropdownMenuItem>
        <DropdownMenuItem
          onClick={() => {
            setSession("signed-out")
            navigate("/sign-in")
          }}
        >
          <LogOutIcon />
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function SidebarBody({ onNavigate, footer }: { onNavigate?: () => void; footer?: ReactNode }) {
  return (
    <>
      <NexusLogo className="px-2" />
      <div className="mt-6 flex-1 overflow-y-auto">
        <NavItems onNavigate={onNavigate} />
      </div>
      {footer}
    </>
  )
}

export function AppShell() {
  const [menuOpen, setMenuOpen] = useState(false)

  return (
    <div className="flex h-svh overflow-hidden bg-background">
      <aside className="hidden w-60 shrink-0 flex-col border-r px-3 py-4 md:flex">
        <SidebarBody footer={<UserMenu />} />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-2 border-b px-3 py-2 md:hidden">
          <Button variant="ghost" size="icon" aria-label="Open menu" onClick={() => setMenuOpen(true)}>
            <MenuIcon />
          </Button>
          <NexusLogo />
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>

      <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
        <SheetContent side="left" className="gap-0 px-3 py-4 data-[side=left]:w-64">
          <SheetTitle className="sr-only">Menu</SheetTitle>
          <SidebarBody onNavigate={() => setMenuOpen(false)} footer={<UserMenu />} />
        </SheetContent>
      </Sheet>
    </div>
  )
}
