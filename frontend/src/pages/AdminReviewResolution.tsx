import React, { useMemo, useState } from 'react'
import {
  CheckCircle2,
  ClipboardCheck,
  Search,
  AlertTriangle,
  Eye,
} from 'lucide-react'
import { api } from '../api/client'
import {
  CATEGORY_LABELS,
  formatLanguageLabel,
  type GrievanceSummary,
} from '../types/grievance'
import { DemoSeedTag, PriorityBadge, StatusBadge } from '../components/StatusBadge'

interface AdminReviewResolutionProps {
  grievances: GrievanceSummary[]
  onRefresh: () => void
  onSelectGrievance: (id: number) => void
}

export const AdminReviewResolution: React.FC<AdminReviewResolutionProps> = ({
  grievances,
  onRefresh,
  onSelectGrievance,
}) => {
  const [statusFilter, setStatusFilter] = useState('')
  const [search, setSearch] = useState('')
  const [activeId, setActiveId] = useState<number | null>(null)

  const [officerName, setOfficerName] = useState('Field Operations Officer')
  const [actionTaken, setActionTaken] = useState('')
  const [evidenceSummary, setEvidenceSummary] = useState('')
  const [evidenceRef, setEvidenceRef] = useState('')
  const [resStatus, setResStatus] = useState<'IN_PROGRESS' | 'RESOLVED'>('RESOLVED')
  const [ackRef, setAckRef] = useState('')
  const [ackNote, setAckNote] = useState('')
  const [notifyEmail, setNotifyEmail] = useState('')
  const [forwardingBusy, setForwardingBusy] = useState(false)
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const filtered = useMemo(() => {
    return grievances.filter((g) => {
      if (statusFilter && g.status !== statusFilter) return false
      if (search.trim()) {
        const q = search.toLowerCase()
        const hay = `${g.tracking_id} ${g.locality} ${g.citizen_name} ${g.original_text} ${g.english_summary || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [grievances, statusFilter, search])

  const selectedGrievance =
    grievances.find((g) => g.id === activeId) || null

  const handleResolutionSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedGrievance) return
    setSaving(true)
    setNotice(null)
    try {
      const updated = await api.submitResolution(selectedGrievance.id, {
        officer_name: officerName.trim(),
        action_taken: actionTaken.trim(),
        evidence_summary: evidenceSummary.trim() || undefined,
        evidence_reference: evidenceRef.trim() || undefined,
        resolution_status: resStatus,
      })
      setNotice({
        type: 'ok',
        text: `Resolution update saved for ${updated.tracking_id} (status: ${updated.status}).`,
      })
      setActionTaken('')
      setEvidenceSummary('')
      setEvidenceRef('')
      onRefresh()
    } catch (err) {
      setNotice({ type: 'err', text: (err as Error).message })
    } finally {
      setSaving(false)
    }
  }

  const handleEscalate = async (g: GrievanceSummary) => {
    try {
      await api.updateStatus(g.id, {
        status: 'ESCALATED',
        actor_name: officerName.trim() || 'Admin Supervisor',
        note: 'Escalated from Admin Review Console due to SLA urgency or recurring issue.',
      })
      setNotice({ type: 'ok', text: `${g.tracking_id} escalated and logged to audit trail.` })
      onRefresh()
    } catch (err) {
      setNotice({ type: 'err', text: (err as Error).message })
    }
  }

  const handleRetryForward = async () => {
    if (!selectedGrievance) return
    setForwardingBusy(true)
    setNotice(null)
    try {
      const updated = await api.forwardGrievance(selectedGrievance.id)
      setNotice({
        type: 'ok',
        text: `n8n forwarding attempted for ${updated.tracking_id}: ${updated.forwarding_status} (webhook: ${updated.latest_webhook_status || 'N/A'}).`,
      })
      onRefresh()
    } catch (err) {
      setNotice({ type: 'err', text: (err as Error).message })
    } finally {
      setForwardingBusy(false)
    }
  }

  const handleAcknowledge = async () => {
    if (!selectedGrievance) return
    setForwardingBusy(true)
    setNotice(null)
    try {
      const updated = await api.acknowledgeGrievance(selectedGrievance.id, {
        acknowledged_by: officerName.trim() || 'Admin Supervisor',
        department_reference: ackRef.trim() || undefined,
        note: ackNote.trim() || undefined,
        source: 'ADMIN_MANUAL',
      })
      setAckRef('')
      setAckNote('')
      setNotice({
        type: 'ok',
        text: `Department acknowledgement recorded for ${updated.tracking_id} (${updated.acknowledgement_status}).`,
      })
      onRefresh()
    } catch (err) {
      setNotice({ type: 'err', text: (err as Error).message })
    } finally {
      setForwardingBusy(false)
    }
  }

  const handleNotifyCitizen = async () => {
    if (!selectedGrievance) return
    setForwardingBusy(true)
    setNotice(null)
    try {
      const updated = await api.notifyCitizen(selectedGrievance.id, {
        recipient_email: notifyEmail.trim() || undefined,
        actor_name: officerName.trim() || 'Admin Dispatcher',
      })
      setNotifyEmail('')
      setNotice({
        type: 'ok',
        text: `Citizen email notification status for ${updated.tracking_id}: ${updated.citizen_email_status}.`,
      })
      onRefresh()
    } catch (err) {
      setNotice({ type: 'err', text: (err as Error).message })
    } finally {
      setForwardingBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      {/* Filter Bar */}
      <div className="civic-card p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by tracking ID, locality, citizen, or text..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-xs"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-xs"
        >
          <option value="">All Statuses</option>
          {[
            'PENDING_REVIEW',
            'ASSIGNED',
            'IN_PROGRESS',
            'RESOLVED',
            'REOPENED',
            'ESCALATED',
            'CLOSED',
          ].map((st) => (
            <option key={st} value={st}>
              {st.replace(/_/g, ' ')}
            </option>
          ))}
        </select>
        <span className="text-xs font-semibold text-slate-600">
          {filtered.length} record(s)
        </span>
      </div>

      {notice && (
        <div
          className={`p-3 rounded-lg text-xs font-medium border ${
            notice.type === 'ok'
              ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
              : 'bg-red-50 text-red-800 border-red-200'
          }`}
        >
          {notice.text}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Table */}
        <div className="civic-card xl:col-span-8 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#EAF1F8] text-[#1D416B] font-semibold border-b border-[#C9D9E9]">
                <tr>
                  <th className="px-4 py-2.5">Tracking ID</th>
                  <th className="px-4 py-2.5">Issue & Locality</th>
                  <th className="px-4 py-2.5">Department</th>
                  <th className="px-4 py-2.5">Forwarding / Ack</th>
                  <th className="px-4 py-2.5">Priority</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAE5D8]">
                {filtered.map((g) => {
                  const selected = g.id === activeId
                  return (
                    <tr
                      key={g.id}
                      className={`${selected ? 'bg-[#EAF1F8]/60' : 'hover:bg-stone-50'} transition-colors`}
                    >
                      <td className="px-4 py-3 font-semibold text-[#142B4A] whitespace-nowrap">
                        <div className="flex items-center gap-1.5">
                          {g.tracking_id}
                          {g.is_demo_seed && <DemoSeedTag />}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-[#142B4A]">
                          {CATEGORY_LABELS[g.predicted_category || 'other']} · {g.locality}
                        </div>
                        <div className="text-[11px] text-slate-500 line-clamp-1">
                          {g.english_summary || g.original_text}
                        </div>
                        <div className="text-[10.5px] text-slate-600 mt-0.5 flex flex-wrap gap-x-2">
                          <span>Pref: {formatLanguageLabel(g.selected_language).split(' ')[0]}</span>
                          <span className={g.preferred_language_differs ? 'font-semibold text-amber-800' : 'text-[#1D416B] font-medium'}>
                            Det: {formatLanguageLabel(g.detected_language).split(' ')[0]}
                          </span>
                          <span className="capitalize">
                            {g.input_mode === 'voice'
                              ? `Voice${g.transcription_language ? ` (${g.transcription_language})` : ''}`
                              : 'Typed'}
                          </span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        {g.assigned_department?.name || (
                          <span className="text-amber-700 italic">Awaiting approval</span>
                        )}
                      </td>
                      <td className="px-4 py-3 space-y-1">
                        <div className="flex flex-wrap gap-1">
                          <StatusBadge
                            status={g.forwarding_status || 'NOT_APPROVED'}
                            className="text-[10px] px-2 py-0"
                          />
                        </div>
                        <div className="text-[10px] text-slate-500">
                          Email: <span className="font-semibold text-slate-700">{(g.citizen_email_status || 'NOT_SENT').replace(/_/g, ' ')}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <PriorityBadge level={g.priority_level} score={g.priority_score} />
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1.5">
                          <StatusBadge status={g.status} />
                          {g.is_overdue && (
                            <AlertTriangle className="w-3.5 h-3.5 text-red-600" aria-label="Overdue SLA" />
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap space-x-1.5">
                        <button
                          onClick={() => setActiveId(g.id)}
                          className="px-2 py-1 rounded bg-[#142B4A] text-white text-[11px] font-medium hover:bg-[#1D416B]"
                        >
                          Update
                        </button>
                        <button
                          onClick={() => onSelectGrievance(g.id)}
                          className="p-1 rounded border border-[#CFC8B9] text-[#1D416B] hover:bg-[#EAF1F8]"
                          title="View full audit trail"
                        >
                          <Eye className="w-3.5 h-3.5 inline" />
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Official Resolution & Evidence Form */}
        <div className="civic-card xl:col-span-4 p-5 space-y-4 h-fit">
          <div>
            <h3 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
              <ClipboardCheck className="w-4 h-4 text-[#3976B9]" />
              Submit Official Resolution
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Select a complaint from the table to log action taken and supporting evidence.
            </p>
          </div>

          {!selectedGrievance ? (
            <div className="p-5 rounded-lg bg-[#FAF7EF] border border-dashed border-[#CEC7B7] text-center text-xs text-slate-500">
              Click <strong>Update</strong> on any grievance row to submit resolution details.
            </div>
          ) : (
            <form onSubmit={handleResolutionSubmit} className="space-y-3 text-xs">
              <div className="p-3 rounded-lg bg-[#EAF1F8] border border-[#C3D5E8] space-y-1">
                <div className="flex items-center justify-between font-bold text-[#142B4A]">
                  <span>{selectedGrievance.tracking_id}</span>
                  <StatusBadge status={selectedGrievance.status} />
                </div>
                <p className="text-slate-700">{selectedGrievance.locality}</p>
                <p className="text-[11px] text-slate-700 pt-1 border-t border-[#C3D5E8]">
                  <strong>Original:</strong> {selectedGrievance.original_text}
                </p>
                <div className="text-[10.5px] text-[#1D416B] flex flex-wrap gap-x-3 gap-y-0.5">
                  <span><strong>Preferred:</strong> {formatLanguageLabel(selectedGrievance.selected_language)}</span>
                  <span><strong>Detected:</strong> {formatLanguageLabel(selectedGrievance.detected_language)}</span>
                  <span><strong>Mode:</strong> {selectedGrievance.input_mode === 'voice' ? 'Voice' : 'Typed'}</span>
                  {selectedGrievance.input_mode === 'voice' && selectedGrievance.transcription_language && (
                    <span><strong>Transcription Hint:</strong> <span className="font-mono">{selectedGrievance.transcription_language}</span></span>
                  )}
                </div>
              </div>

              <div>
                <label className="block font-semibold text-[#142B4A] mb-1">
                  Responsible Officer Name *
                </label>
                <input
                  type="text"
                  required
                  value={officerName}
                  onChange={(e) => setOfficerName(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#142B4A] mb-1">
                  Resolution Status
                </label>
                <select
                  value={resStatus}
                  onChange={(e) =>
                    setResStatus(e.target.value as 'IN_PROGRESS' | 'RESOLVED')
                  }
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white"
                >
                  <option value="IN_PROGRESS">Mark In Progress</option>
                  <option value="RESOLVED">Mark Resolved (with evidence)</option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-[#142B4A] mb-1">
                  Action Taken *
                </label>
                <textarea
                  rows={3}
                  required
                  minLength={8}
                  value={actionTaken}
                  onChange={(e) => setActionTaken(e.target.value)}
                  placeholder="Describe field work, repairs, or interim mitigation..."
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#142B4A] mb-1">
                  Evidence Summary
                </label>
                <input
                  type="text"
                  value={evidenceSummary}
                  onChange={(e) => setEvidenceSummary(e.target.value)}
                  placeholder="e.g., Pressure test reading, work-order #WO-248"
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#142B4A] mb-1">
                  Evidence Document / Photo Reference
                </label>
                <input
                  type="text"
                  value={evidenceRef}
                  onChange={(e) => setEvidenceRef(e.target.value)}
                  placeholder="URL or inspection record reference ID"
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white"
                />
              </div>

              <div className="flex flex-col gap-2 pt-1">
                <button
                  type="submit"
                  disabled={saving}
                  className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-lg bg-[#142B4A] text-white font-semibold hover:bg-[#1D416B] disabled:opacity-60"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  {saving ? 'Saving...' : 'Save Resolution Record'}
                </button>
                <button
                  type="button"
                  onClick={() => handleEscalate(selectedGrievance)}
                  className="w-full px-4 py-2 rounded-lg border border-red-300 bg-red-50 text-red-800 font-semibold hover:bg-red-100"
                >
                  Escalate Complaint
                </button>
              </div>

              {/* Forwarding, Acknowledgement & Citizen Email Controls */}
              <div className="pt-4 mt-4 border-t border-[#E0DACD] space-y-2.5">
                <h4 className="text-xs font-bold text-[#142B4A]">
                  Forwarding, Acknowledgement &amp; Citizen Email
                </h4>
                <div className="flex flex-wrap gap-1.5">
                  <StatusBadge status={selectedGrievance.forwarding_status || 'NOT_APPROVED'} />
                  <StatusBadge status={selectedGrievance.acknowledgement_status || 'NOT_FORWARDED'} />
                  <StatusBadge status={selectedGrievance.citizen_email_status || 'NOT_SENT'} />
                </div>
                {selectedGrievance.department_reference && (
                  <p className="text-[11px] text-slate-600 font-mono">
                    Dept Ref: {selectedGrievance.department_reference}
                  </p>
                )}
                <div className="grid grid-cols-1 gap-2">
                  <input
                    type="text"
                    value={ackRef}
                    onChange={(e) => setAckRef(e.target.value)}
                    placeholder="Department ack / ticket reference (optional)"
                    className="w-full px-3 py-1.5 rounded-lg border border-[#CFC8B9] bg-white text-[11px]"
                  />
                  <input
                    type="text"
                    value={ackNote}
                    onChange={(e) => setAckNote(e.target.value)}
                    placeholder="Acknowledgement note (optional)"
                    className="w-full px-3 py-1.5 rounded-lg border border-[#CFC8B9] bg-white text-[11px]"
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      disabled={forwardingBusy}
                      onClick={handleRetryForward}
                      className="px-2.5 py-2 rounded-lg bg-[#EAF1F8] border border-[#C3D5E8] text-[#1D416B] text-[11px] font-semibold hover:bg-[#DCE9F5] disabled:opacity-60"
                    >
                      Retry n8n Forward
                    </button>
                    <button
                      type="button"
                      disabled={forwardingBusy}
                      onClick={handleAcknowledge}
                      className="px-2.5 py-2 rounded-lg bg-emerald-700 text-white text-[11px] font-semibold hover:bg-emerald-800 disabled:opacity-60"
                    >
                      Record Dept. Ack
                    </button>
                  </div>
                  <input
                    type="email"
                    value={notifyEmail}
                    onChange={(e) => setNotifyEmail(e.target.value)}
                    placeholder="Override citizen email (optional)"
                    className="w-full px-3 py-1.5 rounded-lg border border-[#CFC8B9] bg-white text-[11px]"
                  />
                  <button
                    type="button"
                    disabled={forwardingBusy}
                    onClick={handleNotifyCitizen}
                    className="w-full px-2.5 py-2 rounded-lg border border-[#CFC8B9] bg-white text-[#142B4A] text-[11px] font-semibold hover:bg-stone-50 disabled:opacity-60"
                  >
                    Send / Retry Citizen Email
                  </button>
                </div>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
