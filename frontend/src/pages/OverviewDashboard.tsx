import React from 'react'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  FileText,
  GitFork,
  MapPin,
  RotateCcw,
} from 'lucide-react'
import {
  CATEGORY_LABELS,
  LANGUAGE_LABELS,
  type CivicPulseOverview,
  type GovernanceMetrics,
  type GrievanceSummary,
} from '../types/grievance'
import type { PageKey } from '../components/Layout'
import { DemoSeedTag, MvpEngineTag, PriorityBadge, StatusBadge } from '../components/StatusBadge'

interface OverviewDashboardProps {
  metrics: GovernanceMetrics | null
  grievances: GrievanceSummary[]
  civicPulse: CivicPulseOverview | null
  onNavigate: (page: PageKey) => void
  onSelectGrievance: (id: number) => void
}

export const OverviewDashboard: React.FC<OverviewDashboardProps> = ({
  metrics,
  grievances,
  civicPulse,
  onNavigate,
  onSelectGrievance,
}) => {
  const k = metrics?.kpis

  const kpiCards = [
    {
      label: 'Total Grievances',
      value: k?.total_complaints ?? 0,
      sub: `${k?.live_submission_count ?? 0} live · ${k?.demo_seed_count ?? 0} dev seed`,
      icon: FileText,
      accent: 'text-[#142B4A] bg-[#EAF1F8]',
    },
    {
      label: 'Pending Routing Review',
      value: k?.pending_review ?? 0,
      sub: 'Require admin approval',
      icon: GitFork,
      accent: 'text-amber-800 bg-amber-50',
    },
    {
      label: 'Overdue SLA',
      value: k?.overdue_complaints ?? 0,
      sub: `${k?.escalated_complaints ?? 0} escalated`,
      icon: AlertTriangle,
      accent: 'text-red-800 bg-red-50',
    },
    {
      label: 'Resolved / Closed',
      value: k?.resolved_complaints ?? 0,
      sub: `Avg ${k?.avg_resolution_hours ?? 0} hrs`,
      icon: CheckCircle2,
      accent: 'text-emerald-800 bg-emerald-50',
    },
    {
      label: 'Reopened Issues',
      value: k?.reopened_complaints ?? 0,
      sub: 'Unsatisfactory citizen feedback',
      icon: RotateCcw,
      accent: 'text-rose-800 bg-rose-50',
    },
    {
      label: 'Hotspot Signals',
      value: civicPulse?.hotspot_signal_count ?? 0,
      sub: 'For field investigation',
      icon: MapPin,
      accent: 'text-[#1D416B] bg-[#EAF1F8]',
    },
  ]

  const recentGrievances = grievances.slice(0, 7)

  return (
    <div className="space-y-6">
      {/* Executive Banner */}
      <div className="rounded-xl bg-[#142B4A] text-white p-5 sm:p-6 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="space-y-1.5 max-w-2xl">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-[11px] font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-[#3976B9]/40 border border-[#76A8DF]/40 text-[#EAF1F8]">
              Civic Intelligence Command
            </span>
            <MvpEngineTag compact />
          </div>
          <h3 className="text-xl sm:text-2xl font-bold tracking-tight">
            Multilingual Grievance Classification, Smart Routing & Accountability
          </h3>
          <p className="text-xs sm:text-sm text-[#C7D9EB] leading-relaxed">
            Every AI recommendation requires authorised administrator approval or override.
            Geo-clusters are displayed as investigation signals, never proof of failure.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5 shrink-0">
          <button
            onClick={() => onNavigate('submit')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold bg-[#FFFDF7] text-[#142B4A] hover:bg-[#EAF1F8] transition-colors"
          >
            Submit Telugu Demo Complaint
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => onNavigate('routing')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold bg-[#3976B9] text-white hover:bg-[#2F66A3] transition-colors"
          >
            Review Queue ({k?.pending_review ?? 0})
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3.5">
        {kpiCards.map((card) => {
          const Icon = card.icon
          return (
            <div key={card.label} className="civic-card p-4 flex flex-col justify-between gap-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold text-slate-600 leading-tight">
                  {card.label}
                </span>
                <span className={`p-1.5 rounded-lg ${card.accent}`}>
                  <Icon className="w-3.5 h-3.5" />
                </span>
              </div>
              <div>
                <div className="text-2xl font-bold text-[#142B4A]">{card.value}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">{card.sub}</div>
              </div>
            </div>
          )
        })}
      </div>

      {/* Main Split */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Recent Grievances Table */}
        <div className="civic-card lg:col-span-2 overflow-hidden flex flex-col">
          <div className="px-5 py-4 border-b border-[#E2DDD0] flex items-center justify-between">
            <div>
              <h4 className="text-sm font-bold text-[#142B4A]">Recent Grievance Activity</h4>
              <p className="text-xs text-slate-500">
                Click any row to open full AI explanation, routing decision, and audit trail
              </p>
            </div>
            <button
              onClick={() => onNavigate('admin')}
              className="text-xs font-semibold text-[#3976B9] hover:text-[#1D416B]"
            >
              Manage all →
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#EAF1F8]/70 text-[#1D416B] font-semibold border-b border-[#D4E0ED]">
                <tr>
                  <th className="px-4 py-2.5">Tracking ID</th>
                  <th className="px-4 py-2.5">Category & Lang</th>
                  <th className="px-4 py-2.5">Locality</th>
                  <th className="px-4 py-2.5">Priority</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAE5D8]">
                {recentGrievances.map((g) => (
                  <tr
                    key={g.id}
                    onClick={() => onSelectGrievance(g.id)}
                    className="hover:bg-[#EAF1F8]/50 cursor-pointer transition-colors"
                  >
                    <td className="px-4 py-3 font-semibold text-[#142B4A] whitespace-nowrap">
                      <div className="flex items-center gap-1.5">
                        {g.tracking_id}
                        {g.is_demo_seed && <DemoSeedTag />}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-[#142B4A]">
                        {CATEGORY_LABELS[g.predicted_category || g.citizen_selected_category || 'other'] || 'Other'}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {LANGUAGE_LABELS[g.detected_language || g.selected_language] || g.selected_language}
                        {typeof g.classification_confidence === 'number'
                          ? ` · Conf ${Math.round(g.classification_confidence * 100)}%`
                          : ''}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{g.locality}</td>
                    <td className="px-4 py-3">
                      <PriorityBadge level={g.priority_level} score={g.priority_score} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5">
                        <StatusBadge status={g.status} />
                        {g.is_overdue && (
                          <Clock className="w-3.5 h-3.5 text-red-600" aria-label="Overdue" />
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Side Column: Lifecycle + Top Hotspot Signals */}
        <div className="space-y-5">
          <div className="civic-card p-5 space-y-3">
            <h4 className="text-sm font-bold text-[#142B4A]">
              Routing Governance Snapshot
            </h4>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between items-center">
                <span className="text-slate-600">AI Recommendation Acceptance</span>
                <span className="font-bold text-emerald-800">
                  {k?.routing_acceptance_rate ?? 0}%
                </span>
              </div>
              <div className="h-2 rounded-full bg-stone-200 overflow-hidden">
                <div
                  className="h-full bg-emerald-600 rounded-full"
                  style={{ width: `${k?.routing_acceptance_rate ?? 0}%` }}
                />
              </div>
              <div className="flex justify-between items-center pt-1">
                <span className="text-slate-600">Administrator Override Rate</span>
                <span className="font-bold text-orange-700">
                  {k?.routing_override_rate ?? 0}%
                </span>
              </div>
              <div className="h-2 rounded-full bg-stone-200 overflow-hidden">
                <div
                  className="h-full bg-orange-500 rounded-full"
                  style={{ width: `${k?.routing_override_rate ?? 0}%` }}
                />
              </div>
              <p className="text-[11px] text-slate-500 pt-1">
                Based on {k?.total_reviewed_decisions ?? 0} human-reviewed routing decisions.
              </p>
            </div>
          </div>

          <div className="civic-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-sm font-bold text-[#142B4A]">CivicPulse Signals</h4>
              <button
                onClick={() => onNavigate('civicpulse')}
                className="text-xs font-semibold text-[#3976B9]"
              >
                Open map →
              </button>
            </div>
            {(civicPulse?.clusters || []).slice(0, 3).map((cluster) => (
              <div
                key={cluster.cluster_id}
                className="p-3 rounded-lg bg-[#EAF1F8] border border-[#C7D9EB] text-xs space-y-1"
              >
                <div className="flex items-center justify-between font-semibold text-[#142B4A]">
                  <span>{cluster.category_label}</span>
                  <span className="text-[#1D416B]">{cluster.complaint_count} complaints</span>
                </div>
                <p className="text-slate-600 text-[11px]">{cluster.summary}</p>
              </div>
            ))}
            <p className="text-[10.5px] text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-2.5 py-1.5">
              Signals guide field verification — not proof of infrastructure failure.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
