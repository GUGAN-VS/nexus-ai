import type { ReactNode } from "react"
import { Label } from "@/components/ui/label"
import { describedBy } from "@/lib/aria"
import { cn } from "@/lib/utils"

/** Label + control + one line of help or error text. Pass `aria-invalid` and `aria-describedby={describedBy(id)}` (from @/lib/aria) to the control. */
export function Field({
  id,
  label,
  hint,
  error,
  children,
}: {
  id: string
  label: string
  hint?: ReactNode
  error?: string | null
  children: ReactNode
}) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {error ? (
        <p id={describedBy(id)} className="text-xs text-destructive">
          {error}
        </p>
      ) : hint ? (
        <p id={describedBy(id)} className="text-xs text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  )
}

/** Two or three mutually exclusive options, shown as a segmented control. */
export function Segmented<T extends string>({
  value,
  onChange,
  options,
  label,
  className,
}: {
  value: T
  onChange: (value: T) => void
  options: { value: T; label: string }[]
  label: string
  className?: string
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cn("inline-flex rounded-lg border bg-muted/60 p-0.5", className)}
    >
      {options.map((option) => {
        const selected = option.value === value
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => onChange(option.value)}
            className={cn(
              "flex-1 rounded-md px-3 py-1 text-sm font-medium text-foreground/70 transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50",
              selected && "bg-background text-foreground shadow-sm",
            )}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}
