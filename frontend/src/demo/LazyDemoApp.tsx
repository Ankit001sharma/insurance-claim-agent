import { lazy } from 'react'

/** The /demo sample, loaded only on /demo, so its bundled data never reaches the real app. */
export const LazyDemoApp = lazy(() => import('./DemoApp'))
