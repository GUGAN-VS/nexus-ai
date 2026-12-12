import { useEffect, useState } from "react"
import { useStore } from "@/lib/prototype-store"

/** With "Slow loading" on in the demo panel, a page shows its loading state for 1.5 s. */
export function useSimulatedLoading(): boolean {
  const { demo } = useStore()
  const [loading, setLoading] = useState(demo.slowLoading)

  useEffect(() => {
    if (!demo.slowLoading) {
      setLoading(false)
      return
    }
    setLoading(true)
    const timer = window.setTimeout(() => setLoading(false), 1500)
    return () => window.clearTimeout(timer)
  }, [demo.slowLoading])

  return loading
}
