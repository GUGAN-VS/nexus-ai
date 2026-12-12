import { useState } from "react"
import type { ReactNode } from "react"
import { useLocation, useNavigate } from "react-router"
import {
  ChevronDownIcon,
  DownloadIcon,
  EllipsisIcon,
  FileTextIcon,
  MessageSquareIcon,
  RotateCwIcon,
  SearchIcon,
  SearchXIcon,
  Share2Icon,
  Trash2Icon,
  UploadIcon,
} from "lucide-react"
import { toast } from "sonner"
import { EmptyState } from "@/components/empty-state"
import { Page, PageHeader } from "@/components/page-header"
import { ServerErrorState, TableSkeleton } from "@/components/page-states"
import { StatusBadge } from "@/components/status-badge"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { canAccess, canManage, useStore } from "@/lib/prototype-store"
import { useDialogTarget } from "@/lib/use-dialog-target"
import { useSimulatedLoading } from "@/lib/use-simulated-loading"
import { formatSize } from "@/lib/format"
import type { Doc, DocStatus } from "@/mocks/data"
import { DeleteDocumentDialog } from "./delete-document-dialog"
import { ShareDialog } from "./share-dialog"
import { UploadDialog } from "./upload-dialog"

type Tab = "mine" | "shared" | "all"
type StatusFilter = DocStatus | "any"

const statusLabels: Record<StatusFilter, string> = {
  any: "Any status",
  ready: "Ready",
  processing: "Processing",
  uploaded: "Uploaded",
  failed: "Failed",
}

const statusHints: Partial<Record<DocStatus, string>> = {
  uploaded: "Waiting to be processed.",
  processing: "Being read and indexed. You can ask about it once it's Ready.",
}

export function DocumentsPage() {
  const { me, docs, users, demo, retryDoc } = useStore()
  const location = useLocation()
  const navigate = useNavigate()
  const loading = useSimulatedLoading()
  const isAdmin = me.role === "admin"

  const [tab, setTab] = useState<Tab>("mine")
  const [query, setQuery] = useState("")
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("any")
  const [uploadOpen, setUploadOpen] = useState(Boolean((location.state as { openUpload?: boolean } | null)?.openUpload))
  const share = useDialogTarget<Doc>()
  const remove = useDialogTarget<Doc>()

  // If the demo role switches to User while "All documents" is open
  const activeTab: Tab = tab === "all" && !isAdmin ? "mine" : tab

  const lists: Record<Tab, Doc[]> = {
    mine: docs.filter((d) => d.ownerId === me.id),
    shared: docs.filter((d) => d.ownerId !== me.id && d.sharedWith.includes(me.id)),
    all: docs,
  }
  const q = query.trim().toLowerCase()
  const rows = lists[activeTab].filter(
    (d) => d.name.toLowerCase().includes(q) && (statusFilter === "any" || d.status === statusFilter),
  )
  const filtering = q !== "" || statusFilter !== "any"

  const userName = (id: string) => users.find((u) => u.id === id)?.name ?? "Unknown user"
  const firstName = (id: string) => userName(id).split(" ")[0]
  const sharedSummary = (d: Doc) => {
    if (d.sharedWith.length === 0) return <span className="text-muted-foreground">Only you</span>
    const names = d.sharedWith.slice(0, 2).map(firstName).join(", ")
    const more = d.sharedWith.length - 2
    return more > 0 ? `${names} +${more}` : names
  }

  const retry = (d: Doc) => {
    retryDoc(d.id)
    toast.info(`Retrying "${d.name}"`, { description: "It goes back into the processing queue." })
  }

  const askAbout = (d: Doc) => navigate("/chat", { state: { scopeDocIds: [d.id] } })

  const emptyStates: Record<Tab, ReactNode> = {
    mine: (
      <EmptyState
        icon={UploadIcon}
        title="No documents yet"
        description="Upload a PDF or TXT file. Once it's Ready, you can ask questions about it."
        action={
          <Button onClick={() => setUploadOpen(true)}>
            <UploadIcon />
            Upload
          </Button>
        }
      />
    ),
    shared: (
      <EmptyState
        icon={Share2Icon}
        title="Nothing shared with you yet"
        description="When someone shares a document with you, it shows up here. You can read it and ask about it."
      />
    ),
    all: (
      <EmptyState icon={FileTextIcon} title="No documents on this server yet" description="Documents uploaded by any user show up here." />
    ),
  }

  let body: ReactNode
  if (demo.serverError) {
    body = <ServerErrorState what="your documents" />
  } else if (loading) {
    body = <TableSkeleton />
  } else if (lists[activeTab].length === 0) {
    body = emptyStates[activeTab]
  } else if (rows.length === 0) {
    body = (
      <EmptyState
        icon={SearchXIcon}
        title="No documents match"
        description="Try a different name, or clear the filters."
        action={
          <Button
            variant="outline"
            onClick={() => {
              setQuery("")
              setStatusFilter("any")
            }}
          >
            Clear filters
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
              <TableHead className="pl-4">Name</TableHead>
              {activeTab === "mine" ? <TableHead>Shared with</TableHead> : <TableHead>Owner</TableHead>}
              <TableHead>Size</TableHead>
              <TableHead>Uploaded</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="w-12 pr-4">
                <span className="sr-only">Actions</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((d) => {
              const manage = canManage(d, me)
              const canAsk = d.status === "ready" && (canAccess(d, me) || isAdmin)
              return (
                <TableRow key={d.id}>
                  <TableCell className="max-w-80 pl-4 whitespace-normal">
                    <div className="flex items-start gap-2.5">
                      <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted text-[10px] font-semibold text-foreground/70">
                        {d.name.toLowerCase().endsWith(".txt") ? "TXT" : "PDF"}
                      </span>
                      <div className="min-w-0">
                        <p className="truncate font-medium">{d.name}</p>
                        {d.status === "failed" ? (
                          <p className="text-xs text-red-700">
                            {d.failureReason}
                            {manage && (
                              <>
                                {" "}
                                <button
                                  type="button"
                                  onClick={() => retry(d)}
                                  className="font-medium text-foreground underline underline-offset-4"
                                >
                                  Retry
                                </button>
                              </>
                            )}
                          </p>
                        ) : (
                          statusHints[d.status] && <p className="text-xs text-muted-foreground">{statusHints[d.status]}</p>
                        )}
                      </div>
                    </div>
                  </TableCell>
                  <TableCell>{activeTab === "mine" ? sharedSummary(d) : d.ownerId === me.id ? "You" : userName(d.ownerId)}</TableCell>
                  <TableCell className="tabular-nums">{formatSize(d.sizeBytes)}</TableCell>
                  <TableCell>{d.uploadedAt}</TableCell>
                  <TableCell>
                    <StatusBadge status={d.status} />
                  </TableCell>
                  <TableCell className="pr-4">
                    <DropdownMenu>
                      <DropdownMenuTrigger render={<Button variant="ghost" size="icon-sm" aria-label={`Actions for ${d.name}`} />}>
                        <EllipsisIcon />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end" className="w-52">
                        <DropdownMenuItem disabled={!canAsk} onClick={() => askAbout(d)}>
                          <MessageSquareIcon />
                          Ask about this document
                        </DropdownMenuItem>
                        <DropdownMenuItem onClick={() => toast.info("Download isn't part of the prototype", { description: "In the real app this downloads the original file." })}>
                          <DownloadIcon />
                          Download
                        </DropdownMenuItem>
                        {manage && (
                          <>
                            <DropdownMenuItem onClick={() => share.show(d)}>
                              <Share2Icon />
                              Share…
                            </DropdownMenuItem>
                            {d.status === "failed" && (
                              <DropdownMenuItem onClick={() => retry(d)}>
                                <RotateCwIcon />
                                Retry processing
                              </DropdownMenuItem>
                            )}
                            <DropdownMenuSeparator />
                            <DropdownMenuItem variant="destructive" onClick={() => remove.show(d)}>
                              <Trash2Icon />
                              Delete…
                            </DropdownMenuItem>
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

  return (
    <Page>
      <PageHeader
        title="Documents"
        description="Upload files, see their status, and share them with your team."
        actions={
          <Button onClick={() => setUploadOpen(true)}>
            <UploadIcon />
            Upload
          </Button>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs value={activeTab} onValueChange={(value) => setTab(value as Tab)}>
          <TabsList>
            <TabsTrigger value="mine">My documents ({lists.mine.length})</TabsTrigger>
            <TabsTrigger value="shared">Shared with me ({lists.shared.length})</TabsTrigger>
            {isAdmin && <TabsTrigger value="all">All documents ({lists.all.length})</TabsTrigger>}
          </TabsList>
        </Tabs>
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-foreground/50" aria-hidden />
            <Input
              aria-label="Search by name"
              placeholder="Search by name"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-56 pl-8"
            />
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button variant="outline" />}>
              {statusLabels[statusFilter]}
              <ChevronDownIcon className="text-foreground/60" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-40">
              <DropdownMenuRadioGroup value={statusFilter} onValueChange={(value) => setStatusFilter(value as StatusFilter)}>
                {(Object.keys(statusLabels) as StatusFilter[]).map((key) => (
                  <DropdownMenuRadioItem key={key} value={key}>
                    {statusLabels[key]}
                  </DropdownMenuRadioItem>
                ))}
              </DropdownMenuRadioGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      {body}

      {activeTab === "shared" && lists.shared.length > 0 && !demo.serverError && !loading && (
        <p className="text-xs text-muted-foreground">
          Shared documents are view-and-ask only. Only the owner or an Admin can share, retry or delete them.
        </p>
      )}
      {activeTab === "all" && !filtering && lists.all.length > 0 && !demo.serverError && !loading && (
        <p className="text-xs text-muted-foreground">
          As an Admin you see every document. Your chats still search only your own and shared documents, unless you add others to a chat.
        </p>
      )}

      <UploadDialog open={uploadOpen} onOpenChange={setUploadOpen} />
      <ShareDialog key={`share-${share.key}`} doc={share.target} open={share.open} onOpenChange={share.setOpen} />
      <DeleteDocumentDialog doc={remove.target} open={remove.open} onOpenChange={remove.setOpen} />
    </Page>
  )
}
