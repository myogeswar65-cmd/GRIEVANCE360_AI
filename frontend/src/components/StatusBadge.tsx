import React from 'react'

const STATUS_STYLE: Record<string, string> = {
  SUBMITTED: 'bg-slate-100 text-slate-700 border-slate-300',
  ANALYZED: 'bg-sky-50 text-sky-800 border-sky-200',
  PENDING_REVIEW: 'bg-amber-50 text-amber-800 border-amber-300',
  PENDING_APPROVAL: 'bg-amber-50 text-amber-800 border-amber-300',
  ASSIGNED: 'bg-[#EAF1F8] text-[#1D416B] border-[#B6CBE0]',
  IN_PROGRESS: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  RESOLVED: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  CLOSED: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  REOPENED: 'bg-rose-50 text-rose-800 border-rose-300',
  ESCALATED: 'bg-red-100 text-red-900 border-red-300',
  APPROVED: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  OVERRIDDEN: 'bg-orange-50 text-orange-800 border-orange-300',
  SKIPPED_NOT_CONFIGURED: 'bg-slate-100 text-slate-700 border-slate-300',
  DELIVERED: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  FAILED: 'bg-red-50 text-red-800 border-red-300',
  NOT_APPROVED: 'bg-slate-100 text-slate-600 border-slate-300',
  NOT_FORWARDED: 'bg-slate-100 text-slate-600 border-slate-300',
  PENDING_FORWARD: 'bg-amber-50 text-amber-800 border-amber-300',
  PENDING_ACK: 'bg-sky-50 text-sky-800 border-sky-200',
  FORWARDED: 'bg-[#EAF1F8] text-[#1D416B] border-[#B6CBE0]',
  FORWARDING_FAILED: 'bg-red-50 text-red-800 border-red-300',
  ACKNOWLEDGED: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  SENT: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  NOT_SENT: 'bg-slate-100 text-slate-600 border-slate-300',
  NO_EMAIL: 'bg-stone-100 text-stone-600 border-stone-300',
}

const PRIORITY_STYLE: Record<string, string> = {
  CRITICAL: 'bg-red-100 text-red-900 border-red-300',
  HIGH: 'bg-orange-100 text-orange-900 border-orange-300',
  MEDIUM: 'bg-amber-50 text-amber-800 border-amber-300',
  LOW: 'bg-slate-100 text-slate-700 border-slate-300',
}

export const StatusBadge: React.FC<{ status: string; className?: string }> = ({
  status,
  className = '',
}) => {
  const style = STATUS_STYLE[status] || 'bg-slate-100 text-slate-700 border-slate-300'
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap ${style} ${className}`}
    >
      {status.replace(/_/g, ' ')}
    </span>
  )
}

export const PriorityBadge: React.FC<{
  level: string
  score?: number
  className?: string
}> = ({ level, score, className = '' }) => {
  const style = PRIORITY_STYLE[level] || PRIORITY_STYLE.MEDIUM
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${style} ${className}`}
    >
      <span>{level}</span>
      {typeof score === 'number' && <span className="opacity-75">{Math.round(score)}</span>}
    </span>
  )
}

export const MvpEngineTag: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <span
    className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-[#EAF1F8] text-[#1D416B] border border-[#C3D5E8]"
    title="Deterministic multilingual rule + cross-lingual lexical/TF-IDF MVP engine. Not a deployed LLM."
  >
    <span className="w-1.5 h-1.5 rounded-full bg-[#3976B9]" />
    {compact ? 'MVP Rule Engine' : 'MVP Heuristic Engine (not a deployed LLM)'}
  </span>
)

export const DemoSeedTag: React.FC = () => (
  <span
    className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wide bg-stone-100 text-stone-600 border border-stone-300"
    title="Realistic development seed record for hackathon demonstration"
  >
    Dev Seed
  </span>
)
