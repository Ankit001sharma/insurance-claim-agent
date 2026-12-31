import { Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { RootRedirect } from './components/RootRedirect'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { CasePage } from './pages/CasePage'
import { CasesPage } from './pages/CasesPage'
import { ClientPage } from './pages/ClientPage'
import { ClientsPage } from './pages/ClientsPage'
import { ComingSoon } from './pages/ComingSoon'
import { DeadlinesPage } from './pages/DeadlinesPage'
import { DraftPage } from './pages/DraftPage'
import { LoginPage } from './pages/LoginPage'
import { NewCasePage } from './pages/NewCasePage'
import { NotFoundPage } from './pages/NotFoundPage'
import { RulesPage } from './pages/RulesPage'
import { SettingsPage } from './pages/SettingsPage'
import { WelcomePage } from './pages/WelcomePage'

export default function App() {
  return (
    <Routes>
      <Route index element={<RootRedirect />} />
      <Route path="login" element={<LoginPage />} />
      <Route path="welcome" element={<WelcomePage />} />
      <Route element={<Layout />}>
        <Route path="cases" element={<CasesPage />} />
        <Route path="cases/new" element={<NewCasePage />} />
        <Route path="cases/:id" element={<CasePage />} />
        <Route path="cases/:id/drafts/:kind" element={<DraftPage />} />
        <Route path="clients" element={<ClientsPage />} />
        <Route path="clients/:id" element={<ClientPage />} />
        <Route path="approvals" element={<ApprovalsPage />} />
        <Route path="deadlines" element={<DeadlinesPage />} />
        <Route path="rules" element={<RulesPage />} />
        <Route path="traces" element={<ComingSoon title="Agent traces" what="For now, open a case: What the agents did lists every step, with a link to its Langfuse trace when tracing is on." />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
