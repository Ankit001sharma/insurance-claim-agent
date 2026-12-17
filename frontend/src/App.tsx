import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { CasePage } from './pages/CasePage'
import { CasesPage } from './pages/CasesPage'
import { ComingSoon } from './pages/ComingSoon'
import { NewCasePage } from './pages/NewCasePage'
import { NotFoundPage } from './pages/NotFoundPage'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/cases" replace />} />
        <Route path="cases" element={<CasesPage />} />
        <Route path="cases/new" element={<NewCasePage />} />
        <Route path="cases/:id" element={<CasePage />} />
        <Route path="cases/:id/drafts/:kind" element={<ComingSoon title="Draft" day={24} what="Read the letter, see each paragraph's sources, approve it or ask for changes." />} />
        <Route path="approvals" element={<ComingSoon title="Approvals" day={24} what="Drafts waiting for you to approve them, across all cases." />} />
        <Route path="deadlines" element={<ComingSoon title="Deadlines" day={24} what="Every open and overdue deadline across cases, soonest first." />} />
        <Route path="rules" element={<ComingSoon title="Rules library" day={24} what="The deadline rules and grounds, with their sources and effective dates." />} />
        <Route path="traces" element={<ComingSoon title="Agent traces" day={23} what="Each case page will show what every agent did, with a link to its Langfuse trace." />} />
        <Route path="settings" element={<ComingSoon title="Settings" day={25} what="Model in use, fake mode and the simulated date." />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
