import { DownloadIcon, FileTextIcon, FileWarningIcon } from "lucide-react"
import { toast } from "sonner"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import type { Citation } from "@/mocks/data"

/** CHT-05: the cited passage. HIS-04: or why it can't be shown. */
export function SourceSheet({
  citation,
  available,
  open,
  onOpenChange,
}: {
  citation: Citation | null
  available: boolean
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="data-[side=right]:sm:max-w-md">
        {citation && (
          <>
            <SheetHeader>
              <SheetTitle>Source {citation.n}</SheetTitle>
              <SheetDescription>
                {citation.docName}
                {citation.page !== null && ` · page ${citation.page}`}
              </SheetDescription>
            </SheetHeader>
            <div className="grid gap-4 px-4">
              {available ? (
                <>
                  <div className="grid gap-2">
                    <p className="text-xs font-medium text-muted-foreground">Passage used for the answer</p>
                    <blockquote className="rounded-lg border-l-4 border-blue-300 bg-blue-50/60 p-3 text-sm leading-relaxed">
                      {citation.excerpt}
                    </blockquote>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <FileTextIcon className="size-4 text-foreground/60" aria-hidden />
                    <span className="truncate">{citation.docName}</span>
                  </div>
                  <div>
                    <Button
                      variant="outline"
                      onClick={() =>
                        toast.info("Download isn't part of the prototype", {
                          description: "In the real app this downloads the original file.",
                        })
                      }
                    >
                      <DownloadIcon />
                      Download original
                    </Button>
                  </div>
                </>
              ) : (
                <Alert>
                  <FileWarningIcon />
                  <AlertTitle>Source no longer available</AlertTitle>
                  <AlertDescription>
                    This document was deleted, or your access to it was removed. The answer is kept, but this passage can't be opened.
                  </AlertDescription>
                </Alert>
              )}
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  )
}
