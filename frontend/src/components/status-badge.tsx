import { CircleAlertIcon, CircleCheckIcon, ClockIcon, LoaderCircleIcon } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import type { DocStatus } from "@/lib/api-types"

// Colour is never the only signal: every status also has an icon and a text label.
const styles: Record<DocStatus, { label: string; className: string }> = {
  uploaded: { label: "Uploaded", className: "border-zinc-200 bg-zinc-50 text-zinc-700" },
  processing: { label: "Processing", className: "border-blue-200 bg-blue-50 text-blue-700" },
  ready: { label: "Ready", className: "border-green-200 bg-green-50 text-green-700" },
  failed: { label: "Failed", className: "border-red-200 bg-red-50 text-red-700" },
}

export function StatusBadge({ status }: { status: DocStatus }) {
  const { label, className } = styles[status]
  return (
    <Badge variant="outline" className={cn(className)}>
      {status === "uploaded" && <ClockIcon aria-hidden />}
      {status === "processing" && <LoaderCircleIcon className="animate-spin" aria-hidden />}
      {status === "ready" && <CircleCheckIcon aria-hidden />}
      {status === "failed" && <CircleAlertIcon aria-hidden />}
      {label}
    </Badge>
  )
}
