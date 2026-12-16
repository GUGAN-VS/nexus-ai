import { Link } from "react-router"
import { CompassIcon, LockIcon } from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { Page } from "@/components/page-header"
import { buttonVariants } from "@/components/ui/button"

export function NotFoundPage() {
  return (
    <Page>
      <EmptyState
        icon={CompassIcon}
        title="Page not found"
        description="The link may be wrong, or the page was moved."
        action={
          <Link to="/" className={buttonVariants({ variant: "outline" })}>
            Go to the home page
          </Link>
        }
      />
    </Page>
  )
}

export function ForbiddenPage() {
  return (
    <Page>
      <EmptyState
        icon={LockIcon}
        title="You don't have access to this page"
        description="Only Admins can manage users and settings. If you need something changed, ask an Admin."
        action={
          <Link to="/" className={buttonVariants({ variant: "outline" })}>
            Go to the home page
          </Link>
        }
      />
    </Page>
  )
}
