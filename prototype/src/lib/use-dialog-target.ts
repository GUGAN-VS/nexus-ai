import { useState } from "react"

/**
 * State for a dialog that acts on one item (share this document, delete this user...).
 * `key` changes on every open, so a dialog keyed by it starts with fresh form state.
 */
export function useDialogTarget<T>() {
  const [target, setTarget] = useState<T | null>(null)
  const [open, setOpen] = useState(false)
  const [key, setKey] = useState(0)

  const show = (item: T) => {
    setTarget(item)
    setKey((k) => k + 1)
    setOpen(true)
  }

  return { target, open, key, setOpen, show }
}
