import React, { useEffect, useState } from 'react'
import {
  BrainCircuit,
  Languages,
  Layers,
  RefreshCw,
  AlertCircle,
  GitCompare,
} from 'lucide-react'
import { api } from '../api/client'
import {
  CATEGORY_LABELS,
  LANGUAGE_LABELS,
  formatLanguageLabel,
  type GrievanceDetail,
  type GrievanceSummary,
} from '../types/grievance'
import { DemoSeedTag, MvpEngineTag, StatusBadge } from '../components/StatusBadge'

interface GrievanceIntelligenceProps {
  grievances: GrievanceSummary[]
  initialSelectedId?: number | null
  onRefresh: () => void
  onSelectGrievance: (id: number) => void
}

export const GrievanceIntelligence: React.FC<GrievanceIntelligenceProps> = ({
  grievances,
  initialSelectedId,
  onRefresh,
  onSelectGrievance,
}) => {
  const [selectedId, setSelectedId] = useState<number | null>(
    initialSelectedId || grievances[0]?.id || null
  )
  const [detail, setDetail] = useState<GrievanceDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [reanalyzing, setReanalyzing] = useState(false)

  useEffect(() => {
    if (initialSelectedId) setSelectedId(initialSelectedId)
    else if (!selectedId && grievances.length > 0) setSelectedId(grievances[0].id)
  }, [initialSelectedId, grievances, selectedId])

  useEffect(() => {
    if (!selectedId) return
    let cancelled = false
    setLoading(true)
    api
      .getGrievance(selectedId)
      .then((res) => {
        if (!cancelled) setDetail(res)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [selectedId])

  const handleReanalyze = async () => {
    if (!selectedId) return
    setReanalyzing(true)
    try {
      const updated = await api.reanalyze(selectedId)
      setDetail(updated)
      onRefresh()
    } finally {
      setReanalyzing(false)
    }
  }

  const analysis = detail?.analysis
  const scoreEntries = analysis
    ? Object.entries(analysis.category_scores_json).sort((a, b) => b[1] - a[1])
    : []

  return (
    <div className="space-y-5">
      {/* Honest MVP notice */}
      <div className="p-3.5 rounded-xl bg-[#EAF1F8] border border-[#C3D5E8] flex flex-wrap items-center justify-between gap-2 text-xs text-[#1D416B]">
        <div className="flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0 text-[#3976B9]" />
          <span>
            <strong>Transparency Notice:</strong> Language ID, classification, and similarity
            below are produced by our deterministic MVP lexical/concept-vector engine (not a
            deployed LLM). Similar complaints are surfaced as signals and are{' '}
            <strong>never automatically merged</strong>.
          </span>
        </div>
        <MvpEngineTag compact />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Complaint selector list */}
        <div className="civic-card lg:col-span-4 overflow-hidden flex flex-col max-h-[680px]">
          <div className="px-4 py-3 border-b border-[#E3DDD0] bg-[#FAF6EC]">
            <h3 className="text-sm font-bold text-[#142B4A]">
              Analyzed Complaints ({grievances.length})
            </h3>
          </div>
          <div className="divide-y divide-[#ECE7DA] overflow-y-auto">
            {grievances.map((g) => {
              const active = g.id === selectedId
              return (
                <button
                  key={g.id}
                  onClick={() => setSelectedId(g.id)}
                  className={`w-full text-left px-4 py-3 transition-colors ${
                    active ? 'bg-[#EAF1F8] border-l-4 border-[#3976B9]' : 'hover:bg-stone-50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-xs font-bold text-[#142B4A] flex items-center gap-1.5">
                      {g.tracking_id}
                      {g.is_demo_seed && <DemoSeedTag />}
                    </span>
                    <span className="text-[11px] font-semibold text-[#1D416B]">
                      {LANGUAGE_LABELS[g.detected_language || g.selected_language]?.split(' ')[0]}
                    </span>
                  </div>
                  <p className="text-xs text-slate-700 line-clamp-2 mb-1.5">
                    {g.original_text}
                  </p>
                  <div className="flex items-center justify-between text-[11px] text-slate-500">
                    <span>{CATEGORY_LABELS[g.predicted_category || 'other']}</span>
                    <span>
                      Conf{' '}
                      {typeof g.classification_confidence === 'number'
                        ? `${Math.round(g.classification_confidence * 100)}%`
                        : '—'}
                    </span>
                  </div>
                </button>
              )
            })}
          </div>
        </div>

        {/* Detailed Intelligence Panel */}
        <div className="lg:col-span-8 space-y-4">
          {loading || !detail ? (
            <div className="civic-card p-8 text-center text-sm text-slate-500">
              {loading ? 'Loading intelligence breakdown...' : 'Select a complaint to inspect.'}
            </div>
          ) : (
            <>
              <div className="civic-card p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-bold text-[#142B4A]">
                        {detail.tracking_id}
                      </h3>
                      <StatusBadge status={detail.status} />
                      {detail.is_demo_seed && <DemoSeedTag />}
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {detail.locality} · Submitted via {detail.input_mode} input
                    </p>
                  </div>
                  <button
                    onClick={handleReanalyze}
                    disabled={reanalyzing}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#142B4A] text-white hover:bg-[#1D416B] disabled:opacity-60"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${reanalyzing ? 'animate-spin' : ''}`} />
                    Re-run Analysis
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-3.5 rounded-lg bg-white border border-[#DED8CA]">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
                      Original Complaint Text
                    </div>
                    <p className="text-sm font-medium text-[#142B4A] leading-relaxed">
                      {detail.original_text}
                    </p>
                  </div>
                  <div className="p-3.5 rounded-lg bg-[#EAF1F8] border border-[#C7D9EB]">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#1D416B] mb-1">
                      Multilingual Understanding (English Summary)
                    </div>
                    <p className="text-sm text-[#142B4A] leading-relaxed">
                      {analysis?.english_understanding || '—'}
                    </p>
                  </div>
                </div>

                {/* Preferred vs Detected vs Transcription Language Breakdown */}
                {analysis && (
                  <div className="space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                      <div className="p-3 rounded-lg bg-[#FAF7EF] border border-[#DED8CA]">
                        <div className="text-[11px] font-semibold text-slate-500">
                          Preferred Language
                        </div>
                        <div className="text-sm font-bold text-[#142B4A] mt-0.5">
                          {formatLanguageLabel(detail.selected_language)}
                        </div>
                        <div className="text-[10.5px] text-slate-500">
                          Citizen form selection
                        </div>
                      </div>
                      <div className="p-3 rounded-lg bg-[#EAF1F8] border border-[#C7D9EB]">
                        <div className="text-[11px] font-semibold text-[#1D416B] flex items-center gap-1">
                          <Languages className="w-3.5 h-3.5 text-[#3976B9]" />
                          Detected Complaint Language
                        </div>
                        <div className="text-sm font-bold text-[#142B4A] mt-0.5">
                          {formatLanguageLabel(analysis.detected_language)}
                        </div>
                        <div className="text-[10.5px] text-[#1D416B]">
                          {Math.round(analysis.language_confidence * 100)}% certainty from text
                        </div>
                      </div>
                      <div className="p-3 rounded-lg bg-[#FAF7EF] border border-[#DED8CA]">
                        <div className="text-[11px] font-semibold text-slate-500">
                          Input Mode
                        </div>
                        <div className="text-sm font-bold text-[#142B4A] mt-0.5 capitalize">
                          {detail.input_mode === 'voice' ? 'Voice' : 'Typed'}
                        </div>
                        <div className="text-[10.5px] text-slate-500">
                          Original text preserved
                        </div>
                      </div>
                      {detail.input_mode === 'voice' ? (
                        <div className="p-3 rounded-lg bg-[#FAF7EF] border border-[#DED8CA]">
                          <div className="text-[11px] font-semibold text-slate-500">
                            Transcription Language Hint
                          </div>
                          <div className="text-sm font-bold text-[#142B4A] mt-0.5 font-mono">
                            {detail.transcription_language || 'Not recorded'}
                          </div>
                          <div className="text-[10.5px] text-slate-500">
                            Speech recognition hint
                          </div>
                        </div>
                      ) : (
                        <div className="p-3 rounded-lg bg-[#FAF7EF] border border-[#DED8CA]">
                          <div className="text-[11px] font-semibold text-slate-500 flex items-center gap-1">
                            <BrainCircuit className="w-3.5 h-3.5 text-[#3976B9]" />
                            Predicted Category
                          </div>
                          <div className="text-sm font-bold text-[#1D416B] mt-0.5">
                            {CATEGORY_LABELS[analysis.predicted_category] || analysis.predicted_category}
                          </div>
                          <div className="text-[10.5px] text-slate-500">
                            {Math.round(analysis.classification_confidence * 100)}% confidence
                          </div>
                        </div>
                      )}
                    </div>

                    {(detail.preferred_language_differs || analysis.extracted_signals_json.transcription_language_differs) && (
                      <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
                        <strong>Language Mismatch Noted:</strong> Actual complaint text was independently detected as{' '}
                        <strong>{formatLanguageLabel(analysis.detected_language)}</strong>
                        {detail.preferred_language_differs && (
                          <> (citizen selected <strong>{formatLanguageLabel(detail.selected_language)}</strong> as preferred language)</>
                        )}
                        {analysis.extracted_signals_json.transcription_language_differs && detail.transcription_language && (
                          <> (voice transcription hint was <strong className="font-mono">{detail.transcription_language}</strong>)</>
                        )}.
                      </div>
                    )}

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                      <div className="p-3 rounded-lg bg-white border border-[#DED8CA]">
                        <div className="font-bold text-[#142B4A] mb-0.5">
                          Language Detection Explanation
                        </div>
                        <p className="text-slate-600">{analysis.language_explanation}</p>
                      </div>
                      <div className="p-3 rounded-lg bg-white border border-[#DED8CA]">
                        <div className="font-bold text-[#142B4A] mb-0.5 flex items-center gap-2">
                          <span>
                            Category:{' '}
                            {detail.needs_manual_review
                              ? 'Manual Review Required'
                              : CATEGORY_LABELS[analysis.predicted_category] || analysis.predicted_category}{' '}
                            ({Math.round(analysis.classification_confidence * 100)}%)
                          </span>
                          {detail.needs_manual_review && (
                            <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 border border-amber-300 text-[10px]">
                              Low Confidence
                            </span>
                          )}
                        </div>
                        <p className="text-slate-600">{analysis.classification_explanation}</p>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Category Score Breakdown */}
              {analysis && (
                <div className="civic-card p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                      <Layers className="w-4 h-4 text-[#3976B9]" />
                      8-Category Classification Score Distribution
                    </h4>
                    <span className="text-[11px] text-slate-500">
                      Signals matched: {analysis.extracted_signals_json.matched_terms?.join(', ') || 'none'}
                    </span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-2.5">
                    {scoreEntries.map(([cat, score]) => (
                      <div key={cat} className="space-y-1">
                        <div className="flex justify-between text-xs">
                          <span
                            className={
                              cat === analysis.predicted_category
                                ? 'font-bold text-[#142B4A]'
                                : 'text-slate-600'
                            }
                          >
                            {CATEGORY_LABELS[cat] || cat}
                          </span>
                          <span className="font-mono text-[11px] text-slate-600">
                            {Math.round(score * 100)}%
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-stone-200 overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              cat === analysis.predicted_category
                                ? 'bg-[#3976B9]'
                                : 'bg-slate-400/70'
                            }`}
                            style={{ width: `${Math.max(2, score * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Similar & Related Complaints (Never auto-merged) */}
              <div className="civic-card p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
                    <GitCompare className="w-4 h-4 text-[#3976B9]" />
                    Similar & Related Complaints (
                    {analysis?.similar_complaints_json.length ?? 0})
                  </h4>
                  <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
                    Displayed only — NOT automatically merged
                  </span>
                </div>

                {!analysis?.similar_complaints_json.length ? (
                  <p className="text-xs text-slate-500 py-3">
                    No semantically similar complaints crossed the similarity threshold yet.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {analysis.similar_complaints_json.map((sim) => (
                      <div
                        key={sim.grievance_id}
                        className="p-3.5 rounded-lg bg-[#FAF7EF] border border-[#DDD7C9] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                      >
                        <div className="space-y-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <button
                              onClick={() => onSelectGrievance(sim.grievance_id)}
                              className="text-xs font-bold text-[#3976B9] hover:underline"
                            >
                              {sim.tracking_id}
                            </button>
                            <StatusBadge status={sim.status} />
                            <span className="text-[11px] text-slate-600">
                              {sim.locality}
                              {typeof sim.distance_km === 'number'
                                ? ` · ${sim.distance_km} km away`
                                : ''}
                            </span>
                          </div>
                          <p className="text-xs text-slate-700">{sim.excerpt}</p>
                          {sim.shared_concepts.length > 0 && (
                            <p className="text-[11px] text-[#1D416B]">
                              Shared concepts: {sim.shared_concepts.join(', ')}
                            </p>
                          )}
                        </div>
                        <div className="shrink-0 text-right">
                          <div className="text-sm font-bold text-[#142B4A]">
                            {Math.round(sim.similarity_score * 100)}%
                          </div>
                          <div className="text-[10px] text-slate-500">similarity</div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
