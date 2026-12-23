import React from 'react'

interface PriorityVsConfidenceProps {
  priorityLevel: string
  priorityScore: number
  classificationConfidence?: number | null
  compact?: boolean
}

/**
 * Visually separates rule-based Priority from AI Classification Confidence
 * so administrators never confuse urgency with model certainty.
 */
export const PriorityVsConfidence: React.FC<PriorityVsConfidenceProps> = ({
  priorityLevel,
  priorityScore,
  classificationConfidence,
  compact = false,
}) => {
  const confPct =
    typeof classificationConfidence === 'number'
      ? Math.round(classificationConfidence * 100)
      : null

  const priorityBarColor =
    priorityLevel === 'CRITICAL'
      ? 'bg-red-600'
      : priorityLevel === 'HIGH'
        ? 'bg-orange-500'
        : priorityLevel === 'MEDIUM'
          ? 'bg-amber-500'
          : 'bg-slate-400'

  return (
    <div className={`grid gap-3 ${compact ? 'grid-cols-2' : 'grid-cols-1 sm:grid-cols-2'}`}>
      <div className="p-3 rounded-lg bg-[#FFFDF7] border border-[#DDD7C9]">
        <div className="flex items-center justify-between text-xs mb-1.5">
          <span className="font-semibold text-[#142B4A]">Priority Score (Rule-Based)</span>
          <span className="font-bold text-[#142B4A]">
            {priorityLevel} · {Math.round(priorityScore)}/100
          </span>
        </div>
        <div className="h-2 rounded-full bg-stone-200 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${priorityBarColor}`}
            style={{ width: `${Math.min(100, Math.max(4, priorityScore))}%` }}
          />
        </div>
        {!compact && (
          <p className="text-[11px] text-slate-600 mt-1.5">
            Computed from safety, duration & recurrence rules.
          </p>
        )}
      </div>

      <div className="p-3 rounded-lg bg-[#EAF1F8] border border-[#C7D9EB]">
        <div className="flex items-center justify-between text-xs mb-1.5">
          <span className="font-semibold text-[#1D416B]">AI Classification Confidence</span>
          <span className="font-bold text-[#1D416B]">
            {confPct !== null ? `${confPct}%` : '—'}
          </span>
        </div>
        <div className="h-2 rounded-full bg-white/80 overflow-hidden">
          <div
            className="h-full rounded-full bg-[#3976B9] transition-all"
            style={{ width: `${confPct !== null ? Math.min(100, Math.max(4, confPct)) : 0}%` }}
          />
        </div>
        {!compact && (
          <p className="text-[11px] text-[#1D416B]/80 mt-1.5">
            Model certainty only — kept separate from priority.
          </p>
        )}
      </div>
    </div>
  )
}
