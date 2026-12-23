import React, { useEffect, useState } from 'react'
import {
  CheckCircle2,
  GitFork,
  ShieldAlert,
  SlidersHorizontal,
  Webhook,
} from 'lucide-react'
import { api } from '../api/client'
import type {
  Department,
  GrievanceDetail,
  GrievanceSummary,
  PriorityRule,
} from '../types/grievance'
import { DemoSeedTag, PriorityBadge, StatusBadge } from '../components/StatusBadge'
import { PriorityVsConfidence } from '../components/PriorityVsConfidence'

interface SmartRoutingProps {
  grievances: GrievanceSummary[]
  departments: Department[]
  onRefresh: () => void
  onSelectGrievance: (id: number) => void
}

export const SmartRouting: React.FC<SmartRoutingProps> = ({
  grievances,
  departments,
  onRefresh,
  onSelectGrievance,
}) => {
  const [filterMode, setFilterMode] = useState<'pending' | 'all'>('pending')
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [detail, setDetail] = useState<GrievanceDetail | null>(null)
  const [rules, setRules] = useState<PriorityRule[]>([])
  const [showRules, setShowRules] = useState(false)

  // Admin decision form
  const [adminName, setAdminName] = useState('Municipal Commissioner')
  const [action, setAction] = useState<'APPROVE' | 'OVERRIDE'>('APPROVE')
  const [overrideDeptId, setOverrideDeptId] = useState<number | ''>('')
  const [overrideReason, setOverrideReason] = useState('')
  const [adminNotes, setAdminNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [feedbackMsg, setFeedbackMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const filteredList = grievances.filter((g) =>
    filterMode === 'pending' ? g.status === 'PENDING_REVIEW' : true
  )

  useEffect(() => {
    api.priorityRules().then(setRules).catch(() => {})
  }, [])

  useEffect(() => {
    if (filteredList.length > 0 && !filteredList.some((g) => g.id === selectedId)) {
      setSelectedId(filteredList[0].id)
    } else if (filteredList.length === 0) {
      setSelectedId(null)
      setDetail(null)
    }
  }, [filterMode, grievances, selectedId])

  useEffect(() => {
    if (!selectedId) return
    setFeedbackMsg(null)
    api.getGrievance(selectedId).then((res) => {
      setDetail(res)
      const latest = res.routing_decisions[0]
      setAction('APPROVE')
      setOverrideReason('')
      setAdminNotes('')
      setOverrideDeptId(
        latest?.alternative_departments_json[0]?.department_id || departments[0]?.id || ''
      )
    })
  }, [selectedId, departments])

  const handleRuleWeightSave = async (rule: PriorityRule, newWeight: number) => {
    const updated = await api.updatePriorityRule(rule.id, { max_weight: newWeight })
    setRules((prev) => prev.map((r) => (r.id === rule.id ? updated : r)))
    onRefresh()
    if (selectedId) {
      const fresh = await api.getGrievance(selectedId)
      setDetail(fresh)
    }
  }

  const handleReviewSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!detail) return
    const decision = detail.routing_decisions[0]
    if (!decision) return

    setSubmitting(true)
    setFeedbackMsg(null)
    try {
      const updated = await api.reviewRouting(decision.id, {
        action,
        final_department_id: action === 'OVERRIDE' ? Number(overrideDeptId) : undefined,
        override_reason: action === 'OVERRIDE' ? overrideReason.trim() : undefined,
        admin_notes: adminNotes.trim() || undefined,
        reviewed_by: adminName.trim(),
      })
      setDetail(updated)
      const lastHook = updated.webhook_deliveries[0]
      setFeedbackMsg({
        type: 'ok',
        text: `Decision saved (${updated.routing_decisions[0]?.decision_status}). Assigned to ${updated.assigned_department?.name}. Forwarding: ${updated.forwarding_status || lastHook?.delivery_status || 'N/A'} · Citizen email: ${updated.citizen_email_status || 'N/A'}.`,
      })
      onRefresh()
    } catch (err) {
      setFeedbackMsg({ type: 'err', text: (err as Error).message })
    } finally {
      setSubmitting(false)
    }
  }

  const decision = detail?.routing_decisions[0]

  return (
    <div className="space-y-5">
      {/* Header Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setFilterMode('pending')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              filterMode === 'pending'
                ? 'bg-[#142B4A] text-white'
                : 'bg-[#FFFDF7] text-[#142B4A] border border-[#D4CEC0]'
            }`}
          >
            Pending Review ({grievances.filter((g) => g.status === 'PENDING_REVIEW').length})
          </button>
          <button
            onClick={() => setFilterMode('all')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              filterMode === 'all'
                ? 'bg-[#142B4A] text-white'
                : 'bg-[#FFFDF7] text-[#142B4A] border border-[#D4CEC0]'
            }`}
          >
            All Decisions ({grievances.length})
          </button>
        </div>

        <button
          onClick={() => setShowRules((v) => !v)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#EAF1F8] text-[#1D416B] border border-[#C3D5E8] hover:bg-[#DCE9F5]"
        >
          <SlidersHorizontal className="w-3.5 h-3.5" />
          {showRules ? 'Hide' : 'Configure'} Priority Rules
        </button>
      </div>

      {/* Configurable Priority Rules */}
      {showRules && (
        <div className="civic-card p-5 space-y-3">
          <div>
            <h4 className="text-sm font-bold text-[#142B4A]">
              Configurable Priority Scoring Weights
            </h4>
            <p className="text-xs text-slate-600">
              Adjusting weights recalculates priority for all pending grievances immediately.
              AI classification confidence remains independent.
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {rules.map((rule) => (
              <div key={rule.id} className="p-3.5 rounded-lg bg-[#FAF7EF] border border-[#DDD7C9] space-y-2">
                <div className="flex justify-between text-xs font-bold text-[#142B4A]">
                  <span>{rule.name}</span>
                  <span>{rule.max_weight} pts</span>
                </div>
                <p className="text-[11px] text-slate-600">{rule.description}</p>
                <input
                  type="range"
                  min={10}
                  max={60}
                  value={rule.max_weight}
                  onChange={(e) => handleRuleWeightSave(rule, Number(e.target.value))}
                  className="w-full accent-[#3976B9]"
                />
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Queue list */}
        <div className="civic-card lg:col-span-4 overflow-hidden max-h-[680px] flex flex-col">
          <div className="px-4 py-3 border-b border-[#E3DDD0] bg-[#FAF6EC] text-sm font-bold text-[#142B4A]">
            Routing Queue ({filteredList.length})
          </div>
          <div className="divide-y divide-[#ECE7DA] overflow-y-auto">
            {filteredList.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-500">
                No complaints waiting in this queue.
              </div>
            ) : (
              filteredList.map((g) => (
                <button
                  key={g.id}
                  onClick={() => setSelectedId(g.id)}
                  className={`w-full text-left px-4 py-3 transition-colors ${
                    g.id === selectedId
                      ? 'bg-[#EAF1F8] border-l-4 border-[#3976B9]'
                      : 'hover:bg-stone-50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-xs font-bold text-[#142B4A] flex items-center gap-1.5">
                      {g.tracking_id}
                      {g.is_demo_seed && <DemoSeedTag />}
                    </span>
                    <PriorityBadge level={g.priority_level} score={g.priority_score} />
                  </div>
                  <p className="text-xs text-slate-700 line-clamp-2 mb-1">
                    {g.english_summary || g.original_text}
                  </p>
                  <div className="flex items-center justify-between text-[11px] text-slate-500">
                    <span>{g.locality}</span>
                    <StatusBadge status={g.latest_decision_status || g.status} />
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        {/* Decision Workspace */}
        <div className="lg:col-span-8 space-y-4">
          {!detail || !decision ? (
            <div className="civic-card p-8 text-center text-sm text-slate-500">
              Select a complaint from the queue to review its routing recommendation.
            </div>
          ) : (
            <>
              <div className="civic-card p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-bold text-[#142B4A]">
                        {detail.tracking_id}
                      </h3>
                      <StatusBadge status={decision.decision_status} />
                      <StatusBadge status={detail.status} />
                    </div>
                    <p className="text-xs text-slate-600 mt-0.5">
                      {detail.locality} ·{' '}
                      <button
                        onClick={() => onSelectGrievance(detail.id)}
                        className="text-[#3976B9] font-semibold hover:underline"
                      >
                        View full audit trail
                      </button>
                    </p>
                  </div>
                </div>

                <p className="text-sm text-[#142B4A] font-medium">{detail.original_text}</p>

                {/* Clear separation: Priority vs AI Confidence */}
                <PriorityVsConfidence
                  priorityLevel={decision.priority_level}
                  priorityScore={decision.priority_score}
                  classificationConfidence={decision.classification_confidence}
                />

                {/* Priority Breakdown */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {(['safety', 'duration', 'recurrence'] as const).map((dim) => {
                    const b = decision.priority_breakdown_json[dim]
                    if (!b) return null
                    return (
                      <div key={dim} className="p-3 rounded-lg bg-[#FAF7EF] border border-[#DFD9CB] text-xs space-y-1">
                        <div className="flex justify-between font-bold text-[#142B4A] capitalize">
                          <span>{dim}</span>
                          <span>
                            {b.score}/{b.max_weight}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-600 leading-snug">{b.reason}</p>
                      </div>
                    )
                  })}
                </div>

                {/* Primary & Alternative Departments */}
                <div className="p-4 rounded-lg bg-[#EAF1F8] border border-[#C3D5E8] space-y-2">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#1D416B]">
                    <GitFork className="w-4 h-4 text-[#3976B9]" />
                    Recommended Department
                  </div>
                  <div className="text-base font-bold text-[#142B4A]">
                    {decision.recommended_department?.name}
                  </div>
                  <ul className="list-disc list-inside text-xs text-slate-700 space-y-1">
                    {decision.recommendation_reasons_json.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>

                {decision.alternative_departments_json.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold text-[#142B4A] uppercase tracking-wider">
                      Alternative Department Considerations
                    </h4>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {decision.alternative_departments_json.map((alt) => (
                        <div
                          key={alt.department_id}
                          className="p-3 rounded-lg bg-white border border-[#DCD6C8] text-xs"
                        >
                          <div className="font-bold text-[#142B4A]">{alt.name}</div>
                          <p className="text-[11px] text-slate-600 mt-0.5">{alt.reason}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Administrator Approval / Override Form */}
              <form onSubmit={handleReviewSubmit} className="civic-card p-5 space-y-4">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 text-[#3976B9]" />
                    Authorised Administrator Decision
                  </h4>
                  <span className="text-[11px] text-slate-500 flex items-center gap-1">
                    <Webhook className="w-3.5 h-3.5" /> Triggers n8n forward &amp; citizen email notification
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div>
                    <label className="block font-semibold text-[#142B4A] mb-1">
                      Approving Officer Name *
                    </label>
                    <input
                      type="text"
                      required
                      value={adminName}
                      onChange={(e) => setAdminName(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-[#142B4A] mb-1">
                      Decision Action
                    </label>
                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={() => setAction('APPROVE')}
                        className={`px-3 py-2 rounded-lg font-semibold border transition-colors ${
                          action === 'APPROVE'
                            ? 'bg-emerald-700 text-white border-emerald-800'
                            : 'bg-white text-slate-700 border-[#CFC8B9]'
                        }`}
                      >
                        Approve AI Route
                      </button>
                      <button
                        type="button"
                        onClick={() => setAction('OVERRIDE')}
                        className={`px-3 py-2 rounded-lg font-semibold border transition-colors ${
                          action === 'OVERRIDE'
                            ? 'bg-orange-600 text-white border-orange-700'
                            : 'bg-white text-slate-700 border-[#CFC8B9]'
                        }`}
                      >
                        Override Dept.
                      </button>
                    </div>
                  </div>
                </div>

                {action === 'OVERRIDE' && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs p-3.5 rounded-lg bg-orange-50/70 border border-orange-200">
                    <div>
                      <label className="block font-semibold text-orange-950 mb-1">
                        Select Override Department *
                      </label>
                      <select
                        required
                        value={overrideDeptId}
                        onChange={(e) => setOverrideDeptId(Number(e.target.value))}
                        className="w-full px-3 py-2 rounded-lg border border-orange-300 bg-white text-sm"
                      >
                        {departments.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block font-semibold text-orange-950 mb-1">
                        Mandatory Override Reason *
                      </label>
                      <input
                        type="text"
                        required
                        minLength={5}
                        value={overrideReason}
                        onChange={(e) => setOverrideReason(e.target.value)}
                        placeholder="Explain reason for audit log..."
                        className="w-full px-3 py-2 rounded-lg border border-orange-300 bg-white text-sm"
                      />
                    </div>
                  </div>
                )}

                <div>
                  <label className="block text-xs font-semibold text-[#142B4A] mb-1">
                    Administrator Notes (Optional)
                  </label>
                  <input
                    type="text"
                    value={adminNotes}
                    onChange={(e) => setAdminNotes(e.target.value)}
                    placeholder="Dispatch instruction or escalation note"
                    className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
                  />
                </div>

                {feedbackMsg && (
                  <div
                    className={`p-3 rounded-lg text-xs font-medium border ${
                      feedbackMsg.type === 'ok'
                        ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
                        : 'bg-red-50 text-red-800 border-red-200'
                    }`}
                  >
                    {feedbackMsg.text}
                  </div>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[#142B4A] text-white text-sm font-semibold hover:bg-[#1D416B] disabled:opacity-60"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  {submitting
                    ? 'Saving Decision...'
                    : action === 'APPROVE'
                      ? 'Approve & Assign Department'
                      : 'Override & Assign Department'}
                </button>
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
