import React, { useCallback, useEffect, useState } from 'react'
import { api } from './api/client'
import type {
  CivicPulseOverview,
  Department,
  GovernanceMetrics,
  GrievanceDetail,
  GrievanceSummary,
  HealthInfo,
  IntegrationsStatus,
} from './types/grievance'
import { Layout, type PageKey } from './components/Layout'
import { GrievanceDrawer } from './components/GrievanceDrawer'
import { OverviewDashboard } from './pages/OverviewDashboard'
import { CitizenSubmission } from './pages/CitizenSubmission'
import { GrievanceIntelligence } from './pages/GrievanceIntelligence'
import { SmartRouting } from './pages/SmartRouting'
import { CivicPulseGeo } from './pages/CivicPulseGeo'
import { AdminReviewResolution } from './pages/AdminReviewResolution'
import { GovernancePerformance } from './pages/GovernancePerformance'
import { AIClassificationTesting } from './pages/AIClassificationTesting'

export function App() {
  const [activePage, setActivePage] = useState<PageKey>('overview')
  const [portalMode, setPortalMode] = useState<'citizen' | 'admin'>('admin')

  const [health, setHealth] = useState<HealthInfo | null>(null)
  const [grievances, setGrievances] = useState<GrievanceSummary[]>([])
  const [departments, setDepartments] = useState<Department[]>([])
  const [civicPulse, setCivicPulse] = useState<CivicPulseOverview | null>(null)
  const [metrics, setMetrics] = useState<GovernanceMetrics | null>(null)
  const [integrations, setIntegrations] = useState<IntegrationsStatus | null>(null)

  const [refreshing, setRefreshing] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [drawerGrievanceId, setDrawerGrievanceId] = useState<number | null>(null)
  const [focusedIntelId, setFocusedIntelId] = useState<number | null>(null)

  const loadAll = useCallback(async () => {
    setRefreshing(true)
    setLoadError(null)
    try {
      const [h, g, d, cp, m, ig] = await Promise.all([
        api.health(),
        api.listGrievances(),
        api.departments(),
        api.civicPulse(),
        api.governanceMetrics(),
        api.integrationsStatus(),
      ])
      setHealth(h)
      setGrievances(g)
      setDepartments(d)
      setCivicPulse(cp)
      setMetrics(m)
      setIntegrations(ig)
    } catch (err) {
      setLoadError(
        `Unable to reach the FastAPI backend (${(err as Error).message}). Ensure uvicorn is running on port 8000.`
      )
    } finally {
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  const handleSubmitted = (detail: GrievanceDetail) => {
    setFocusedIntelId(detail.id)
    loadAll()
  }

  const pendingCount = grievances.filter((g) => g.status === 'PENDING_REVIEW').length

  return (
    <Layout
      activePage={activePage}
      onNavigate={(p) => setActivePage(p)}
      portalMode={portalMode}
      onPortalModeChange={setPortalMode}
      health={health}
      pendingCount={pendingCount}
      onRefresh={loadAll}
      refreshing={refreshing}
    >
      {loadError && (
        <div className="mb-5 p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-900">
          <strong>Backend Connection Notice:</strong> {loadError}
        </div>
      )}

      {activePage === 'overview' && (
        <OverviewDashboard
          metrics={metrics}
          grievances={grievances}
          civicPulse={civicPulse}
          onNavigate={(p) => {
            setActivePage(p)
            if (p === 'submit') setPortalMode('citizen')
            else setPortalMode('admin')
          }}
          onSelectGrievance={setDrawerGrievanceId}
        />
      )}

      {activePage === 'submit' && (
        <CitizenSubmission
          onSubmitted={handleSubmitted}
          onNavigate={(p) => {
            setActivePage(p)
            setPortalMode(p === 'submit' ? 'citizen' : 'admin')
          }}
        />
      )}

      {activePage === 'intelligence' && (
        <GrievanceIntelligence
          grievances={grievances}
          initialSelectedId={focusedIntelId}
          onRefresh={loadAll}
          onSelectGrievance={setDrawerGrievanceId}
        />
      )}

      {activePage === 'routing' && (
        <SmartRouting
          grievances={grievances}
          departments={departments}
          onRefresh={loadAll}
          onSelectGrievance={setDrawerGrievanceId}
        />
      )}

      {activePage === 'civicpulse' && (
        <CivicPulseGeo
          data={civicPulse}
          onSelectGrievance={setDrawerGrievanceId}
        />
      )}

      {activePage === 'admin' && (
        <AdminReviewResolution
          grievances={grievances}
          onRefresh={loadAll}
          onSelectGrievance={setDrawerGrievanceId}
        />
      )}

      {activePage === 'governance' && (
        <GovernancePerformance metrics={metrics} integrations={integrations} />
      )}

      {activePage === 'testing' && (
        <AIClassificationTesting departments={departments} />
      )}

      <GrievanceDrawer
        grievanceId={drawerGrievanceId}
        onClose={() => setDrawerGrievanceId(null)}
        onUpdated={loadAll}
      />
    </Layout>
  )
}

export default App
