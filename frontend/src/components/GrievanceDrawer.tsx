import React, { useEffect, useState } from 'react'
import {
  X,
  Clock,
  MapPin,
  FileText,
  History,
  Webhook,
  MessageSquare,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react'
import { api } from '../api/client'
import {
  CATEGORY_LABELS,
  formatLanguageLabel,
  type GrievanceDetail,
} from '../types/grievance'
import { DemoSeedTag, MvpEngineTag, PriorityBadge, StatusBadge } from './StatusBadge'
import { PriorityVsConfidence } from './PriorityVsConfidence'

interface GrievanceDrawerProps {
  grievanceId: number | null
  onClose: () => void
  onUpdated?: () => void
}

export const GrievanceDrawer: React.FC<GrievanceDrawerProps> = ({
  grievanceId,
  onClose,
  onUpdated,
}) => {
  const [detail, setDetail] = useState<GrievanceDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!grievanceId) {
      setDetail(null)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    api
      .getGrievance(grievanceId)
      .then((res) => {
        if (!cancelled) setDetail(res)
      })
      .catch((err) => {
        if (!cancelled) setError(err.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [grievanceId])

  if (!grievanceId) return null

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#142B4A]/40 backdrop-blur-[1px]">
      <div className="w-full max-w-2xl h-full bg-[#F7F3E9] shadow-2xl border-l border-[#C7C1B2] flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 bg-[#142B4A] text-white flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold text-base tracking-wide">
                {detail ? detail.tracking_id : 'Loading record...'}
              </span>
              {detail?.is_demo_seed && <DemoSeedTag />}
            </div>
            <p className="text-xs text-[#C7D9EB] mt-0.5">
              Complete Grievance Lifecycle & Audit Trail
            </p>
          </div>
          <button
            onClick={onClose}
            aria-label="Close drawer"
            className="p-2 rounded-lg hover:bg-white/10 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {loading && (
            <div className="text-sm text-slate-600 py-8 text-center">
              Loading grievance record...
            </div>
          )}
          {error && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
              {error}
            </div>
          )}

          {detail && (
            <>
              {/* Status bar */}
              <div className="civic-card p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <StatusBadge status={detail.status} />
                    <PriorityBadge
                      level={detail.priority_level}
                      score={detail.priority_score}
                    />
                    {detail.is_overdue && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-red-600 text-white">
                        <AlertTriangle className="w-3 h-3" /> Overdue SLA
                      </span>
                    )}
                  </div>
                  <MvpEngineTag compact />
                </div>

                <div className="text-sm text-[#142B4A]">
                  <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">
                    Original Complaint Text (preserved verbatim)
                  </p>
                  <p className="font-medium leading-relaxed">{detail.original_text}</p>
                </div>

                {/* Separated Language Metadata */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                  <div className="p-2 rounded bg-[#FAF7EF] border border-[#E0DACD]">
                    <div className="text-slate-500">Interface Pref.</div>
                    <div className="font-semibold text-[#142B4A]">
                      {formatLanguageLabel(detail.selected_language)}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-[#EAF1F8] border border-[#C7D9EB]">
                    <div className="text-[#1D416B]">Detected Lang.</div>
                    <div className="font-semibold text-[#142B4A]">
                      {formatLanguageLabel(detail.analysis?.detected_language)}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-[#FAF7EF] border border-[#E0DACD]">
                    <div className="text-slate-500">Input Mode</div>
                    <div className="font-semibold text-[#142B4A] capitalize">
                      {detail.input_mode === 'voice' ? 'Voice' : 'Typed'}
                    </div>
                  </div>
                  {detail.input_mode === 'voice' && (
                    <div className="p-2 rounded bg-[#FAF7EF] border border-[#E0DACD]">
                      <div className="text-slate-500">Spoken (ASR)</div>
                      <div className="font-semibold text-[#142B4A]">
                        {formatLanguageLabel(detail.spoken_language || detail.transcription_language)}
                      </div>
                    </div>
                  )}
                </div>

                {detail.english_summary && (
                  <div className="p-3 rounded-lg bg-[#EAF1F8] border border-[#C7D9EB] text-xs text-[#1D416B]">
                    <span className="font-semibold">System Understanding: </span>
                    {detail.english_summary}
                  </div>
                )}

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs pt-1 border-t border-stone-200">
                  <div className="flex items-start gap-1.5">
                    <MapPin className="w-3.5 h-3.5 text-[#3976B9] mt-0.5 shrink-0" />
                    <div>
                      <div className="font-semibold text-[#142B4A]">{detail.locality}</div>
                      <div className="text-slate-500">{detail.ward || 'No ward'}</div>
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Citizen</div>
                    <div className="font-semibold text-[#142B4A]">{detail.citizen_name}</div>
                  </div>
                  <div>
                    <div className="text-slate-500">Assigned Dept.</div>
                    <div className="font-semibold text-[#142B4A]">
                      {detail.assigned_department?.name || 'Awaiting approval'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Priority vs Confidence */}
              <PriorityVsConfidence
                priorityLevel={detail.priority_level}
                priorityScore={detail.priority_score}
                classificationConfidence={detail.classification_confidence}
              />

              {/* AI Analysis */}
              {detail.analysis && (
                <div className="civic-card p-4 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                      <FileText className="w-4 h-4 text-[#3976B9]" />
                      AI Classification Explanation
                    </h4>
                    <span className="text-xs font-semibold text-[#1D416B]">
                      {CATEGORY_LABELS[detail.analysis.predicted_category] || detail.analysis.predicted_category}
                    </span>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed">
                    {detail.analysis.classification_explanation}
                  </p>
                  {detail.needs_manual_routing_review && detail.manual_routing_reason && (
                    <div className="p-2.5 rounded-lg bg-orange-50 border border-orange-200 text-xs text-orange-900">
                      <strong>Competing Authority Notice:</strong> {detail.manual_routing_reason}
                    </div>
                  )}
                  <p className="text-[11px] text-slate-500">
                    Language ID: {detail.analysis.language_explanation} · Engine: {detail.analysis.analysis_engine}
                  </p>
                </div>
              )}

              {/* Resolutions */}
              {detail.resolutions.length > 0 && (
                <div className="civic-card p-4 space-y-2.5">
                  <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-700" />
                    Official Resolution Evidence ({detail.resolutions.length})
                  </h4>
                  {detail.resolutions.map((r) => (
                    <div key={r.id} className="p-3 rounded-lg bg-emerald-50/60 border border-emerald-200 text-xs space-y-1">
                      <div className="flex justify-between font-semibold text-emerald-900">
                        <span>{r.officer_name}</span>
                        <span>{new Date(r.resolved_at).toLocaleString()}</span>
                      </div>
                      <p className="text-slate-800">{r.action_taken}</p>
                      {r.evidence_summary && (
                        <p className="text-slate-600">
                          <strong>Evidence:</strong> {r.evidence_summary}
                        </p>
                      )}
                      {r.evidence_reference && (
                        <p className="text-[#1D416B] break-all">
                          <strong>Reference:</strong> {r.evidence_reference}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {/* Citizen Feedback */}
              {detail.feedback_entries.length > 0 && (
                <div className="civic-card p-4 space-y-2">
                  <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                    <MessageSquare className="w-4 h-4 text-[#3976B9]" />
                    Citizen Feedback
                  </h4>
                  {detail.feedback_entries.map((fb) => (
                    <div key={fb.id} className="p-3 rounded-lg bg-stone-50 border border-stone-200 text-xs">
                      <div className="flex justify-between font-semibold mb-1">
                        <span>Rating: {fb.rating}/5 · {fb.is_satisfied ? 'Satisfied' : 'Unsatisfied'}</span>
                        <span className="text-slate-500">{fb.action_requested !== 'NONE' ? `Action: ${fb.action_requested}` : ''}</span>
                      </div>
                      {fb.comment && <p className="text-slate-700">{fb.comment}</p>}
                    </div>
                  ))}
                </div>
              )}

              {/* Forwarding, Acknowledgement & Citizen Email Status */}
              <div className="civic-card p-4 space-y-2.5">
                <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                  <Webhook className="w-4 h-4 text-[#3976B9]" />
                  Forwarding, Department Acknowledgement &amp; Email Status
                </h4>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
                  <div className="p-2.5 rounded-lg bg-[#FAF7EF] border border-[#DFD9CB] space-y-1">
                    <div className="text-[11px] text-slate-500 font-semibold">n8n Forwarding</div>
                    <StatusBadge status={detail.forwarding_status || 'NOT_APPROVED'} />
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#FAF7EF] border border-[#DFD9CB] space-y-1">
                    <div className="text-[11px] text-slate-500 font-semibold">Dept. Acknowledgement</div>
                    <StatusBadge status={detail.acknowledgement_status || 'NOT_FORWARDED'} />
                    {detail.department_reference && (
                      <div className="text-[11px] text-slate-700 font-mono">
                        Ref: {detail.department_reference}
                      </div>
                    )}
                    {detail.acknowledged_by && (
                      <div className="text-[10.5px] text-slate-500">
                        By: {detail.acknowledged_by}
                      </div>
                    )}
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#FAF7EF] border border-[#DFD9CB] space-y-1">
                    <div className="text-[11px] text-slate-500 font-semibold">Citizen Email</div>
                    <StatusBadge status={detail.citizen_email_status || 'NOT_SENT'} />
                    {detail.citizen_email && (
                      <div className="text-[10.5px] text-slate-600 truncate" title={detail.citizen_email}>
                        {detail.citizen_email}
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Webhook deliveries */}
              {detail.webhook_deliveries.length > 0 && (
                <div className="civic-card p-4 space-y-2">
                  <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                    <Webhook className="w-4 h-4 text-[#3976B9]" />
                    External Webhook Dispatch Log (n8n)
                  </h4>
                  {detail.webhook_deliveries.map((w) => (
                    <div key={w.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs flex flex-col gap-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#142B4A]">{w.event_type}</span>
                        <StatusBadge status={w.delivery_status} />
                      </div>
                      {w.http_status_code && (
                        <p className="text-[10.5px] text-slate-500">HTTP {w.http_status_code}</p>
                      )}
                      {w.response_excerpt && (
                        <p className="text-slate-600 text-[11px]">{w.response_excerpt}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {/* Audit Trail */}
              <div className="civic-card p-4 space-y-3">
                <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                  <History className="w-4 h-4 text-[#3976B9]" />
                  Immutable Audit Trail ({detail.audit_logs.length})
                </h4>
                <ol className="space-y-3 border-l-2 border-[#C7D9EB] pl-4 ml-1">
                  {detail.audit_logs.map((entry) => (
                    <li key={entry.id} className="relative text-xs">
                      <span className="absolute -left-[21px] top-1 w-2.5 h-2.5 rounded-full bg-[#3976B9] border-2 border-[#FFFDF7]" />
                      <div className="flex flex-wrap items-center justify-between gap-1">
                        <span className="font-semibold text-[#142B4A]">
                          {entry.event_type.replace(/_/g, ' ')}
                        </span>
                        <span className="text-[11px] text-slate-500 flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {new Date(entry.created_at).toLocaleString()}
                        </span>
                      </div>
                      <p className="text-slate-700 mt-0.5">{entry.summary}</p>
                      <p className="text-[11px] text-slate-500 mt-0.5">
                        Actor: {entry.actor_name} ({entry.actor_role})
                        {entry.previous_status && entry.new_status && entry.previous_status !== entry.new_status
                          ? ` · ${entry.previous_status} → ${entry.new_status}`
                          : ''}
                      </p>
                    </li>
                  ))}
                </ol>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
