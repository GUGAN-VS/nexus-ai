import { Route, Routes } from "react-router"
import { Toaster } from "@/components/ui/sonner"
import { TooltipProvider } from "@/components/ui/tooltip"
import { ApiCheckPage } from "@/pages/api-check-page"
import { NotFoundPage } from "@/pages/status-pages"

// Pages are copied in from prototype/ in Phase 7, one at a time, as their APIs are built.
// Each one swaps the prototype's mock store for calls through @/lib/api.
export default function App() {
  return (
    <TooltipProvider>
      <Routes>
        <Route path="/" element={<ApiCheckPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
      <Toaster position="top-center" richColors={false} />
    </TooltipProvider>
  )
}
