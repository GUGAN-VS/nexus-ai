import type { ReactNode } from "react"
import { Navigate, Route, Routes, useLocation } from "react-router"
import { AppShell } from "@/components/app-shell"
import { Toaster } from "@/components/ui/sonner"
import { TooltipProvider } from "@/components/ui/tooltip"
import { DemoPanel } from "@/demo/demo-panel"
import { ChatProvider } from "@/lib/chat-store"
import { PrototypeProvider, useStore } from "@/lib/prototype-store"
import { AccountPage } from "@/pages/account"
import { SettingsPage } from "@/pages/admin/settings-page"
import { UsersPage } from "@/pages/admin/users-page"
import { ChatPage } from "@/pages/chat/chat-page"
import { DashboardPage } from "@/pages/dashboard"
import { DocumentsPage } from "@/pages/documents/documents-page"
import { SignInPage } from "@/pages/sign-in"
import { ForbiddenPage, NotFoundPage } from "@/pages/status-pages"

function RequireSignIn() {
  const { session } = useStore()
  const location = useLocation()
  if (session !== "signed-in") return <Navigate to="/sign-in" replace state={{ from: location.pathname }} />
  return <AppShell />
}

function AdminOnly({ children }: { children: ReactNode }) {
  const { me } = useStore()
  return me.role === "admin" ? <>{children}</> : <ForbiddenPage />
}

export default function App() {
  return (
    <PrototypeProvider>
      <ChatProvider>
        <TooltipProvider>
          <Routes>
            <Route path="/sign-in" element={<SignInPage />} />
            <Route element={<RequireSignIn />}>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/documents" element={<DocumentsPage />} />
              <Route path="/chat" element={<ChatPage />} />
              <Route path="/chat/:conversationId" element={<ChatPage />} />
              <Route path="/account" element={<AccountPage />} />
              <Route path="/admin/users" element={<AdminOnly><UsersPage /></AdminOnly>} />
              <Route path="/admin/settings" element={<AdminOnly><SettingsPage /></AdminOnly>} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
          <Toaster position="top-center" richColors={false} />
          {import.meta.env.DEV && <DemoPanel />}
        </TooltipProvider>
      </ChatProvider>
    </PrototypeProvider>
  )
}
