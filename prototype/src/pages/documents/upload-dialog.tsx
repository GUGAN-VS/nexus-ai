import { useRef, useState } from "react"
import type { ChangeEvent, DragEvent } from "react"
import { CircleAlertIcon, CircleCheckIcon, FileTextIcon, UploadIcon, XIcon } from "lucide-react"
import { toast } from "sonner"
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
import { formatSize, newId } from "@/lib/format"
import { cn } from "@/lib/utils"

type Picked = { key: string; name: string; sizeBytes: number; error: string | null }

// Lets you try every case without real files at hand
const sampleFiles = [
  { name: "Holiday Calendar 2027.pdf", size: 431_000 },
  { name: "Scanned Invoice March.pdf", size: 2_310_000 },
  { name: "Team Photo.png", size: 1_820_000 },
  { name: "Annual Report Full Edition.pdf", size: 48_300_000 },
]

export function UploadDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const { maxUploadMb, uploadDocs } = useStore()
  const [files, setFiles] = useState<Picked[]>([])
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  // DOC-02. The real server also checks the file's content, not just its name.
  const validate = (name: string, size: number): string | null => {
    if (!/\.(pdf|txt)$/i.test(name)) return "Only PDF and TXT files can be uploaded."
    if (size === 0) return "This file is empty."
    if (size > maxUploadMb * 1024 * 1024) return `This file is ${formatSize(size)}. The limit is ${maxUploadMb} MB.`
    return null
  }

  const add = (list: { name: string; size: number }[]) =>
    setFiles((current) => [
      ...current,
      ...list.map((f) => ({ key: newId(), name: f.name, sizeBytes: f.size, error: validate(f.name, f.size) })),
    ])

  const onPick = (e: ChangeEvent<HTMLInputElement>) => {
    add(Array.from(e.target.files ?? []))
    e.target.value = ""
  }

  const onDrop = (e: DragEvent<HTMLButtonElement>) => {
    e.preventDefault()
    setDragging(false)
    add(Array.from(e.dataTransfer.files))
  }

  const close = (next: boolean) => {
    onOpenChange(next)
    if (!next) setFiles([])
  }

  const valid = files.filter((f) => !f.error)
  const invalidCount = files.length - valid.length

  const upload = () => {
    uploadDocs(valid.map((f) => ({ name: f.name, sizeBytes: f.sizeBytes })))
    toast.success(valid.length === 1 ? `"${valid[0].name}" uploaded` : `${valid.length} files uploaded`, {
      description: "Processing has started. You can ask about a document once it shows Ready.",
    })
    close(false)
  }

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Upload documents</DialogTitle>
          <DialogDescription>
            PDF or TXT, up to {maxUploadMb} MB each. Scanned or image-only PDFs aren't supported yet.
          </DialogDescription>
        </DialogHeader>

        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={cn(
            "flex flex-col items-center gap-2 rounded-xl border border-dashed px-4 py-8 text-center outline-none transition-colors hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50",
            dragging && "border-primary bg-muted",
          )}
        >
          <UploadIcon className="size-6 text-foreground/70" aria-hidden />
          <span className="text-sm font-medium">Drop files here, or click to choose</span>
          <span className="text-xs text-muted-foreground">You can add several files at once.</span>
        </button>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.txt,application/pdf,text/plain"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={onPick}
        />

        <p className="text-xs text-muted-foreground">
          No files handy?{" "}
          <button type="button" className="font-medium text-foreground underline underline-offset-4" onClick={() => add(sampleFiles)}>
            Add sample files
          </button>{" "}
          (one good, one that fails processing, one wrong type, one too large).
        </p>

        {files.length > 0 && (
          <ul className="grid max-h-56 gap-1 overflow-y-auto" aria-label="Chosen files">
            {files.map((f) => (
              <li key={f.key} className="flex items-start gap-2 rounded-lg border px-2.5 py-2">
                <FileTextIcon className="mt-0.5 size-4 shrink-0 text-foreground/60" aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{f.name}</p>
                  {f.error ? (
                    <p className="flex items-center gap-1 text-xs text-destructive">
                      <CircleAlertIcon className="size-3.5" aria-hidden />
                      {f.error}
                    </p>
                  ) : (
                    <p className="flex items-center gap-1 text-xs text-green-700">
                      <CircleCheckIcon className="size-3.5" aria-hidden />
                      {formatSize(f.sizeBytes)} · ready to upload
                    </p>
                  )}
                </div>
                <Button
                  variant="ghost"
                  size="icon-xs"
                  aria-label={`Remove ${f.name}`}
                  onClick={() => setFiles((current) => current.filter((x) => x.key !== f.key))}
                >
                  <XIcon />
                </Button>
              </li>
            ))}
          </ul>
        )}

        <DialogFooter className="sm:items-center">
          {invalidCount > 0 && (
            <p className="mr-auto text-xs text-foreground/70">
              {invalidCount === 1 ? "1 file has a problem and won't be uploaded." : `${invalidCount} files have problems and won't be uploaded.`}
            </p>
          )}
          <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
          <Button onClick={upload} disabled={valid.length === 0}>
            <UploadIcon />
            {valid.length > 1 ? `Upload ${valid.length} files` : "Upload"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
