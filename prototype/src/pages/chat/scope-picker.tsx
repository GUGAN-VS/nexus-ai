import { ChevronDownIcon, FilesIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Popover, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger } from "@/components/ui/popover"
import type { Doc } from "@/mocks/data"

/** CHT-08: limit a chat to selected documents. `scope` null = all documents the user can access. */
export function ScopePicker({
  scope,
  onChange,
  searchableDocs,
  pickableDocs,
}: {
  scope: string[] | null
  onChange: (scope: string[] | null) => void
  searchableDocs: Doc[]
  pickableDocs: Doc[]
}) {
  const searchableIds = searchableDocs.map((d) => d.id)
  const selected = scope ?? searchableIds
  const otherDocs = pickableDocs.filter((d) => !searchableIds.includes(d.id))
  const selectedCount = selected.filter((id) => pickableDocs.some((d) => d.id === id)).length

  const label =
    scope === null
      ? `All my documents (${searchableDocs.length})`
      : `${selectedCount} selected document${selectedCount === 1 ? "" : "s"}`

  const toggle = (id: string, checked: boolean) => {
    const next = checked ? [...selected, id] : selected.filter((x) => x !== id)
    onChange(next)
  }

  const row = (d: Doc) => {
    const checked = selected.includes(d.id)
    const onlyOne = checked && selectedCount === 1
    return (
      <li key={d.id}>
        <label className="flex cursor-pointer items-center gap-2 rounded-md px-1.5 py-1 text-sm hover:bg-muted/60">
          <Checkbox checked={checked} disabled={onlyOne} onCheckedChange={(value) => toggle(d.id, value)} />
          <span className="truncate">{d.name}</span>
        </label>
      </li>
    )
  }

  return (
    <Popover>
      <PopoverTrigger render={<Button type="button" variant="ghost" size="sm" className="max-w-full text-foreground/80" />}>
        <FilesIcon />
        <span className="truncate">Searching: {label}</span>
        <ChevronDownIcon className="text-foreground/60" />
      </PopoverTrigger>
      <PopoverContent side="top" align="start" className="w-80">
        <PopoverHeader>
          <PopoverTitle>Documents this chat searches</PopoverTitle>
          <PopoverDescription>Only Ready documents can be searched.</PopoverDescription>
        </PopoverHeader>
        <label className="flex cursor-pointer items-center gap-2 rounded-md px-1.5 py-1 text-sm font-medium hover:bg-muted/60">
          <Checkbox checked={scope === null} onCheckedChange={(value) => onChange(value ? null : searchableIds)} />
          All my documents
        </label>
        <ul className="grid max-h-56 gap-0.5 overflow-y-auto">
          {searchableDocs.map(row)}
          {otherDocs.length > 0 && (
            <>
              <li className="px-1.5 pt-2 pb-1 text-xs font-medium text-muted-foreground">Other users' documents (Admin)</li>
              {otherDocs.map(row)}
            </>
          )}
        </ul>
        {selectedCount === 1 && <p className="text-xs text-muted-foreground">A chat needs at least one document.</p>}
      </PopoverContent>
    </Popover>
  )
}
