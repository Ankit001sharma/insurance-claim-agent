import { useEffect } from 'react'

/** Sets the browser tab's title: "<page> · Claim Fighter". */
export function usePageTitle(title: string | undefined) {
  useEffect(() => {
    document.title = title ? `${title} · Claim Fighter` : 'Claim Fighter'
  }, [title])
}
