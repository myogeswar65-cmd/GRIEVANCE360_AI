import React from 'react'
import {
  BarChart3,
  Database,
  ExternalLink,
  Webhook,
  AlertTriangle,
} from 'lucide-react'
import type { GovernanceMetrics, IntegrationsStatus } from '../types/grievance'
import { StatusBadge } from '../components/StatusBadge'

interface GovernancePerformanceProps {
  metrics: GovernanceMetrics | null
  integrations: IntegrationsStatus | null
}

export const GovernancePerformance: React.FC<GovernancePerformanceProps> = ({
  metrics,
  integrations,
}) => {
  if (!metrics) {
    return (
      <div className="civic-card p-8 text-center text-sm text-slate-500">
        Loading governance performance metrics...
      </div>
    )
  }

  const k = metrics.kpis
  const maxDeptTotal = Math.max(
    ...metrics.department_distribution.map((d) => d.total),
    1
  )

  const headlineStats = [
    { label: 'Total Complaints', value: k.total_complaints, tone: 'text-[#142B4A]' },
    { label: 'Pending + Active', value: k.pending_review + k.in_progress, tone: 'text-[#1D416B]' },
    { label: 'Resolved / Closed', value: k.resolved_complaints, tone: 'text-emerald-800' },
    { label: 'Overdue', value: k.overdue_complaints, tone: 'text-red-700' },
    { label: 'Avg Resolution Time', value: `${k.avg_resolution_hours}h`, tone: 'text-[#142B4A]' },
    { label: 'Routing Acceptance', value: `${k.routing_acceptance_rate}%`, tone: 'text-emerald-800' },
    { label: 'Forwarded (n8n)', value: k.forwarded_complaints ?? 0, tone: 'text-[#1D416B]' },
    { label: 'Dept. Acknowledged', value: k.acknowledged_complaints ?? 0, tone: 'text-emerald-800' },
    { label: 'Forwarding Failed', value: k.forwarding_failed_complaints ?? 0, tone: 'text-red-700' },
    { label: 'Citizen Emails Sent', value: k.citizen_emails_sent ?? 0, tone: 'text-[#142B4A]' },
    { label: 'Routing Override', value: `${k.routing_override_rate}%`, tone: 'text-orange-700' },
    { label: 'Reopened Issues', value: k.reopened_complaints, tone: 'text-rose-700' },
  ]

  return (
    <div className="space-y-6">
      {/* KPI Matrix */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
        {headlineStats.map((s) => (
          <div key={s.label} className="civic-card p-4">
            <div className="text-[11px] font-semibold text-slate-600">{s.label}</div>
            <div className={`text-2xl font-bold mt-1 ${s.tone}`}>{s.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Department-wise Distribution */}
        <div className="civic-card p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-[#3976B9]" />
              Department-wise Complaint Distribution
            </h3>
            <span className="text-[11px] text-slate-500">
              {k.unassigned_complaints} awaiting routing approval
            </span>
          </div>
          <div className="space-y-3">
            {metrics.department_distribution.map((dept) => (
              <div key={dept.department_id} className="space-y-1 text-xs">
                <div className="flex justify-between gap-2">
                  <span className="font-semibold text-[#142B4A] truncate">{dept.name}</span>
                  <span className="text-slate-600 shrink-0">
                    <strong>{dept.total}</strong> total · {dept.active} active ·{' '}
                    {dept.resolved} resolved
                    {dept.overdue > 0 && (
                      <span className="text-red-700 font-semibold">
                        {' '}
                        · {dept.overdue} overdue
                      </span>
                    )}
                  </span>
                </div>
                <div className="h-3 rounded-full bg-stone-200 overflow-hidden flex">
                  <div
                    className="h-full bg-[#1D416B]"
                    style={{ width: `${(dept.active / maxDeptTotal) * 100}%` }}
                    title={`Active: ${dept.active}`}
                  />
                  <div
                    className="h-full bg-emerald-600"
                    style={{ width: `${(dept.resolved / maxDeptTotal) * 100}%` }}
                    title={`Resolved: ${dept.resolved}`}
                  />
                </div>
              </div>
            ))}
          </div>
          <div className="flex gap-4 text-[11px] text-slate-600 pt-1">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm bg-[#1D416B]" /> Active
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm bg-emerald-600" /> Resolved
            </span>
          </div>
        </div>

        {/* Repeated Unresolved Issues + Language Split */}
        <div className="space-y-5">
          <div className="civic-card p-5 space-y-3">
            <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-700" />
              Repeated Unresolved Issues
            </h4>
            {metrics.repeated_unresolved_issues.length === 0 ? (
              <p className="text-xs text-slate-500">No repeated unresolved clusters.</p>
            ) : (
              <div className="space-y-2">
                {metrics.repeated_unresolved_issues.map((item) => (
                  <div
                    key={`${item.locality}-${item.category}`}
                    className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 flex justify-between items-center text-xs"
                  >
                    <div>
                      <div className="font-bold text-[#142B4A]">{item.locality}</div>
                      <div className="text-[11px] text-amber-900">{item.category_label}</div>
                    </div>
                    <span className="font-bold text-amber-900 px-2 py-0.5 rounded bg-amber-200/70">
                      {item.active_count} open
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="civic-card p-5 space-y-2.5">
            <h4 className="text-sm font-bold text-[#142B4A]">Intake Language Mix</h4>
            {metrics.language_distribution.map((row) => (
              <div key={row.language} className="flex justify-between text-xs py-1 border-b border-stone-200 last:border-0">
                <span className="font-medium uppercase text-[#1D416B]">{row.language}</span>
                <span className="font-bold text-[#142B4A]">{row.count} complaints</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* External Integrations: n8n, Citizen Email & Power BI */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="civic-card p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
              <Webhook className="w-4 h-4 text-[#3976B9]" />
              n8n Forwarding &amp; Citizen Email Status
            </h4>
            <StatusBadge
              status={
                integrations?.n8n_webhook.configured
                  ? 'DELIVERED'
                  : 'SKIPPED_NOT_CONFIGURED'
              }
            />
          </div>
          <p className="text-xs text-slate-600">
            {integrations?.n8n_webhook.status_note ||
              'Not configured yet. Configure N8N_WEBHOOK_URL and N8N_WEBHOOK_SECRET in backend .env.'}
          </p>
          {integrations?.n8n_webhook.counts && (
            <div className="grid grid-cols-3 gap-2 text-center text-[11px]">
              <div className="p-2 rounded bg-[#EAF1F8] border border-[#C7D9EB]">
                <div className="font-bold text-sm text-[#1D416B]">{integrations.n8n_webhook.counts.forwarded}</div>
                <div className="text-slate-600">Forwarded</div>
              </div>
              <div className="p-2 rounded bg-emerald-50 border border-emerald-200">
                <div className="font-bold text-sm text-emerald-800">{integrations.n8n_webhook.counts.acknowledged}</div>
                <div className="text-slate-600">Acknowledged</div>
              </div>
              <div className="p-2 rounded bg-red-50 border border-red-200">
                <div className="font-bold text-sm text-red-800">{integrations.n8n_webhook.counts.failed}</div>
                <div className="text-slate-600">Failed</div>
              </div>
            </div>
          )}
          <div className="p-2.5 rounded-lg bg-[#FAF7EF] border border-[#E0DACD] text-[11px] space-y-1">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-[#142B4A]">Citizen Email (SMTP)</span>
              <StatusBadge
                status={
                  integrations?.email_notifications?.configured
                    ? 'DELIVERED'
                    : 'SKIPPED_NOT_CONFIGURED'
                }
              />
            </div>
            <p className="text-slate-600">
              {integrations?.email_notifications?.status_note ||
                'Configure EMAIL_ENABLED=true and SMTP_HOST in backend .env to send live emails.'}
            </p>
          </div>
          {integrations?.n8n_webhook.callback_endpoint && (
            <div className="text-[11px] text-slate-600">
              <strong>n8n Ack Callback:</strong>{' '}
              <code className="font-mono text-[#1D416B]">POST {integrations.n8n_webhook.callback_endpoint}</code>
            </div>
          )}
          {integrations && integrations.n8n_webhook.recent_deliveries.length > 0 && (
            <div className="space-y-1.5 pt-1">
              <div className="text-[11px] font-semibold text-[#142B4A]">
                Recent Webhook Events
              </div>
              {integrations.n8n_webhook.recent_deliveries.slice(0, 4).map((d) => (
                <div
                  key={d.id}
                  className="p-2 rounded bg-stone-50 border border-stone-200 flex items-center justify-between text-[11px]"
                >
                  <span className="font-mono text-[#1D416B]">
                    {d.tracking_id ? `${d.tracking_id} · ` : ''}
                    {d.event_type}
                  </span>
                  <StatusBadge status={d.delivery_status} />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="civic-card p-5 space-y-3">
          <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
            <Database className="w-4 h-4 text-[#3976B9]" />
            Power BI Live Data Connectors (CSV &amp; JSON)
          </h4>
          <p className="text-xs text-slate-600">
            {integrations?.power_bi_read_apis.note ||
              'Connect Power BI Desktop via Get Data → Web using any live endpoint below.'}
          </p>
          <div className="space-y-1.5">
            <div className="text-[11px] font-semibold text-[#142B4A]">
              CSV (Recommended for 1-click Power BI Desktop import)
            </div>
            {(
              integrations?.power_bi_read_apis.csv_endpoints || [
                '/api/v1/export/grievances.csv',
                '/api/v1/export/resolutions.csv',
                '/api/v1/export/forwarding.csv',
              ]
            ).map((ep) => (
              <a
                key={ep}
                href={ep}
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-between px-3 py-2 rounded-lg bg-emerald-50 border border-emerald-200 text-xs font-mono text-emerald-900 hover:bg-emerald-100"
              >
                <span>CSV {ep}</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            ))}
          </div>
          <div className="space-y-1.5 pt-1">
            <div className="text-[11px] font-semibold text-[#142B4A]">
              JSON REST Endpoints
            </div>
            {(
              integrations?.power_bi_read_apis.endpoints || [
                '/api/v1/export/grievances',
                '/api/v1/export/resolutions',
                '/api/v1/export/summary',
              ]
            ).map((ep) => (
              <a
                key={ep}
                href={ep}
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-between px-3 py-2 rounded-lg bg-[#EAF1F8] border border-[#C7D9EB] text-xs font-mono text-[#1D416B] hover:bg-[#DCE9F5]"
              >
                <span>GET {ep}</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
