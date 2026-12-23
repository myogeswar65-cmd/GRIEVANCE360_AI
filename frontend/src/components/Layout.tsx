import React from 'react'
import {
  LayoutDashboard,
  FilePlus2,
  BrainCircuit,
  GitFork,
  MapPinned,
  ClipboardCheck,
  BarChart3,
  FlaskConical,
  ShieldCheck,
  UserCircle,
  RefreshCw,
} from 'lucide-react'
import type { HealthInfo } from '../types/grievance'

export type PageKey =
  | 'overview'
  | 'submit'
  | 'intelligence'
  | 'routing'
  | 'civicpulse'
  | 'admin'
  | 'governance'
  | 'testing'

interface NavItem {
  key: PageKey
  label: string
  sublabel: string
  icon: React.FC<{ className?: string }>
  portal: 'citizen' | 'admin'
}

export const NAV_ITEMS: NavItem[] = [
  {
    key: 'overview',
    label: 'Overview Dashboard',
    sublabel: 'Platform snapshot',
    icon: LayoutDashboard,
    portal: 'admin',
  },
  {
    key: 'submit',
    label: 'Citizen Submission',
    sublabel: 'File & track complaint',
    icon: FilePlus2,
    portal: 'citizen',
  },
  {
    key: 'intelligence',
    label: 'AI Intelligence',
    sublabel: 'Multilingual & similarity',
    icon: BrainCircuit,
    portal: 'admin',
  },
  {
    key: 'routing',
    label: 'Smart Routing',
    sublabel: 'Approve or override',
    icon: GitFork,
    portal: 'admin',
  },
  {
    key: 'civicpulse',
    label: 'CivicPulse Geo',
    sublabel: 'Hotspot signals map',
    icon: MapPinned,
    portal: 'admin',
  },
  {
    key: 'admin',
    label: 'Review & Resolution',
    sublabel: 'Evidence & feedback',
    icon: ClipboardCheck,
    portal: 'admin',
  },
  {
    key: 'governance',
    label: 'Governance Metrics',
    sublabel: 'KPIs & BI exports',
    icon: BarChart3,
    portal: 'admin',
  },
  {
    key: 'testing',
    label: 'AI Classification Testing',
    sublabel: 'Voice & accuracy eval',
    icon: FlaskConical,
    portal: 'admin',
  },
]

interface LayoutProps {
  activePage: PageKey
  onNavigate: (page: PageKey) => void
  portalMode: 'citizen' | 'admin'
  onPortalModeChange: (mode: 'citizen' | 'admin') => void
  health: HealthInfo | null
  pendingCount: number
  onRefresh: () => void
  refreshing: boolean
  children: React.ReactNode
}

export const Layout: React.FC<LayoutProps> = ({
  activePage,
  onNavigate,
  portalMode,
  onPortalModeChange,
  health,
  pendingCount,
  onRefresh,
  refreshing,
  children,
}) => {
  const activeMeta = NAV_ITEMS.find((i) => i.key === activePage) || NAV_ITEMS[0]

  return (
    <div className="min-h-screen flex bg-[#F7F3E9] text-[#142B4A]">
      {/* Sidebar */}
      <aside className="hidden lg:flex w-64 shrink-0 flex-col bg-[#142B4A] text-white border-r border-[#0E2038]">
        <div className="px-5 py-5 border-b border-white/10">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-[#3976B9] flex items-center justify-center shadow-sm">
              <ShieldCheck className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-wide leading-tight">
                GRIEVANCE360 AI
              </h1>
              <p className="text-[11px] text-[#B8CDE3] leading-tight">
                Civic Intelligence Platform
              </p>
            </div>
          </div>
        </div>

        {/* Portal Separation Toggle */}
        <div className="px-4 py-3 border-b border-white/10">
          <p className="text-[10px] uppercase tracking-wider text-[#9BB6D3] font-semibold mb-2">
            Experience View
          </p>
          <div className="grid grid-cols-2 gap-1 p-1 rounded-lg bg-[#0E2038]">
            <button
              onClick={() => {
                onPortalModeChange('admin')
                if (activePage === 'submit') onNavigate('overview')
              }}
              className={`px-2 py-1.5 rounded-md text-xs font-medium transition-colors ${
                portalMode === 'admin'
                  ? 'bg-[#3976B9] text-white'
                  : 'text-[#B8CDE3] hover:text-white'
              }`}
            >
              Admin Console
            </button>
            <button
              onClick={() => {
                onPortalModeChange('citizen')
                onNavigate('submit')
              }}
              className={`px-2 py-1.5 rounded-md text-xs font-medium transition-colors ${
                portalMode === 'citizen'
                  ? 'bg-[#3976B9] text-white'
                  : 'text-[#B8CDE3] hover:text-white'
              }`}
            >
              Citizen Portal
            </button>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.filter((item) =>
            portalMode === 'citizen' ? item.key === 'submit' : true
          ).map((item) => {
            const Icon = item.icon
            const isActive = activePage === item.key
            return (
              <button
                key={item.key}
                onClick={() => {
                  onNavigate(item.key)
                  if (item.key === 'submit') onPortalModeChange('citizen')
                  else onPortalModeChange('admin')
                }}
                className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-left transition-colors ${
                  isActive
                    ? 'bg-[#1D416B] text-white shadow-sm border border-[#3976B9]/50'
                    : 'text-[#D3E1EF] hover:bg-white/5 hover:text-white'
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <Icon className="w-4 h-4 shrink-0 text-[#86B3E3]" />
                  <div className="min-w-0">
                    <div className="text-xs font-semibold truncate">{item.label}</div>
                    <div className="text-[10px] text-[#9BB6D3] truncate">
                      {item.sublabel}
                    </div>
                  </div>
                </div>
                {item.key === 'routing' && pendingCount > 0 && (
                  <span className="ml-2 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-400 text-[#142B4A]">
                    {pendingCount}
                  </span>
                )}
              </button>
            )
          })}
        </nav>

        <div className="px-4 py-3 border-t border-white/10 text-[11px] text-[#A5BED8] space-y-1">
          <div className="flex items-center justify-between">
            <span>API Status</span>
            <span className="flex items-center gap-1.5 font-medium text-emerald-300">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              {health ? 'Connected' : 'Checking'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>Database</span>
            <span className="font-mono text-[10px] text-white">
              {health?.database_mode === 'postgresql' ? 'PostgreSQL' : 'SQLite Dev'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>n8n Webhook</span>
            <span className="text-[10px] text-[#DCE7F2]">
              {health?.n8n_webhook_configured ? 'Configured' : 'Standby'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="sticky top-0 z-30 bg-[#FFFDF7]/95 backdrop-blur border-b border-[#DCD6C8] px-4 sm:px-6 py-3 flex items-center justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-base sm:text-lg font-bold text-[#142B4A] truncate">
                {activeMeta.label}
              </h2>
              <span
                className={`hidden sm:inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wide ${
                  portalMode === 'citizen'
                    ? 'bg-[#EAF1F8] text-[#1D416B] border border-[#C3D5E8]'
                    : 'bg-[#142B4A] text-white'
                }`}
              >
                {portalMode === 'citizen' ? 'Citizen Experience' : 'Administrator Workspace'}
              </span>
            </div>
            <p className="text-xs text-slate-600 truncate">
              {portalMode === 'citizen'
                ? 'Submit multilingual civic complaints and track resolution accountability'
                : 'Explainable classification, human-approved routing, geo-intelligence & governance KPIs'}
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={onRefresh}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#EAF1F8] text-[#1D416B] border border-[#C7D9EB] hover:bg-[#DDE9F5] transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              <span className="hidden sm:inline">Refresh</span>
            </button>
            <button
              onClick={() => {
                const next = portalMode === 'citizen' ? 'admin' : 'citizen'
                onPortalModeChange(next)
                onNavigate(next === 'citizen' ? 'submit' : 'overview')
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#142B4A] text-white hover:bg-[#1D416B] transition-colors"
            >
              <UserCircle className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">
                {portalMode === 'citizen' ? 'Switch to Admin' : 'Citizen Portal'}
              </span>
            </button>
          </div>
        </header>

        {/* Mobile navigation strip */}
        <div className="lg:hidden flex gap-1.5 overflow-x-auto px-4 py-2 bg-[#142B4A] text-white">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => {
                onNavigate(item.key)
                onPortalModeChange(item.key === 'submit' ? 'citizen' : 'admin')
              }}
              className={`px-3 py-1.5 rounded-md text-xs font-medium whitespace-nowrap ${
                activePage === item.key ? 'bg-[#3976B9] text-white' : 'text-[#C7D9EB]'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  )
}
