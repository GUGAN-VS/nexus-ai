import type { ReactNode } from "react"
import { CheckIcon, FlaskConicalIcon, RotateCwIcon } from "lucide-react"
import { Segmented } from "@/components/form-bits"
import { Button } from "@/components/ui/button"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Separator } from "@/components/ui/separator"
import { Switch } from "@/components/ui/switch"
import { useStore } from "@/lib/prototype-store"
import type { SignInResult } from "@/lib/prototype-store"
import type { Role } from "@/mocks/data"
import { cn } from "@/lib/utils"

// Prototype-only controls for showing every screen state (ADR-012). Rendered only in `npm run dev`.

const signInOptions: { value: SignInResult; label: string }[] = [
  { value: "success", label: "Signs in" },
  { value: "first-sign-in", label: "First sign-in: must set a new password" },
  { value: "wrong-password", label: "Wrong email or password" },
  { value: "locked", label: "Blocked after 5 failed attempts" },
  { value: "deactivated", label: "Account deactivated" },
]

function ToggleRow({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string
  hint: ReactNode
  checked: boolean
  onChange: (checked: boolean) => void
}) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-3">
      <span>
        <span className="block text-sm font-medium">{label}</span>
        <span className="block text-xs text-muted-foreground">{hint}</span>
      </span>
      <Switch checked={checked} onCheckedChange={onChange} className="mt-0.5" />
    </label>
  )
}

export function DemoPanel() {
  const { demo, setDemo } = useStore()

  return (
    <Popover>
      <PopoverTrigger
        render={<Button variant="outline" size="sm" className="fixed right-4 bottom-4 z-40 bg-background shadow-md" />}
      >
        <FlaskConicalIcon />
        Demo
      </PopoverTrigger>
      <PopoverContent side="top" align="end" className="w-80 gap-4 p-4">
        <div>
          <p className="font-medium">Demo states</p>
          <p className="text-xs text-muted-foreground">Prototype only. This panel is not part of the real app.</p>
        </div>

        <div className="grid gap-1.5">
          <p className="text-sm font-medium">Signed in as</p>
          <Segmented<Role>
            label="Role"
            value={demo.role}
            onChange={(role) => setDemo({ role })}
            options={[
              { value: "admin", label: "Admin" },
              { value: "user", label: "User" },
            ]}
          />
        </div>

        <div className="grid gap-1.5">
          <p className="text-sm font-medium">Next sign-in attempt</p>
          <div role="radiogroup" aria-label="Next sign-in attempt" className="grid gap-0.5">
            {signInOptions.map((option) => {
              const selected = demo.signInResult === option.value
              return (
                <button
                  key={option.value}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  onClick={() => setDemo({ signInResult: option.value })}
                  className={cn(
                    "flex items-center gap-2 rounded-md px-2 py-1 text-left text-sm outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
                    selected && "bg-muted font-medium",
                  )}
                >
                  <CheckIcon className={cn("size-4 shrink-0", !selected && "invisible")} aria-hidden />
                  {option.label}
                </button>
              )
            })}
          </div>
        </div>

        <Separator />

        <div className="grid gap-3">
          <ToggleRow
            label="New user"
            hint="No documents or chats yet. Files you upload now still show."
            checked={demo.emptyData}
            onChange={(emptyData) => setDemo({ emptyData })}
          />
          <ToggleRow
            label="Slow loading"
            hint="Pages show loading placeholders for 1.5 seconds."
            checked={demo.slowLoading}
            onChange={(slowLoading) => setDemo({ slowLoading })}
          />
          <ToggleRow
            label="Server error"
            hint="Pages fail to load and chat answers fail. Retry turns this off."
            checked={demo.serverError}
            onChange={(serverError) => setDemo({ serverError })}
          />
        </div>

        <Separator />

        <Button variant="ghost" size="sm" className="justify-start" onClick={() => window.location.reload()}>
          <RotateCwIcon />
          Reset all mock data
        </Button>
      </PopoverContent>
    </Popover>
  )
}
