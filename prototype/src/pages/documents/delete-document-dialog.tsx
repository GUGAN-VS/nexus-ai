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
import { useStore } from "@/lib/prototype-store"
import type { Doc } from "@/mocks/data"

/** DOC-05: say exactly what gets removed */
export function DeleteDocumentDialog({
  doc,
  open,
  onOpenChange,
}: {
  doc: Doc | null
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { users, me, deleteDoc } = useStore()
  if (!doc) return null

  const owner = users.find((u) => u.id === doc.ownerId)
  const viewers = doc.sharedWith.length

  const confirm = () => {
    deleteDoc(doc.id)
    onOpenChange(false)
    toast.success(`Deleted "${doc.name}"`)
  }

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete this document?</AlertDialogTitle>
          <AlertDialogDescription render={<div />}>
            <p className="font-medium text-foreground">{doc.name}</p>
            {owner && owner.id !== me.id && <p className="mt-1">It belongs to {owner.name}.</p>}
            <ul className="mt-2 list-disc space-y-1 pl-5 text-left">
              <li>The file, its extracted text and its search index are removed.</li>
              {viewers > 0 && (
                <li>
                  {viewers === 1 ? "1 person" : `${viewers} people`} it's shared with will lose access.
                </li>
              )}
              <li>Past chat answers stay, but their citations show "Source no longer available".</li>
            </ul>
            <p className="mt-2">This can't be undone.</p>
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction variant="destructive" onClick={confirm}>
            Delete document
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
