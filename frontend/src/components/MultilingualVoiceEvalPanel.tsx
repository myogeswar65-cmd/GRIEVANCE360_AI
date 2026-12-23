import React, { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  Mic,
  Square,
  Trash2,
  Upload,
  CheckCircle2,
  XCircle,
  Volume2,
} from 'lucide-react'
import { api } from '../api/client'
import {
  CATEGORY_LABELS,
  SUPPORTED_LANGUAGES,
  type Department,
} from '../types/grievance'
import {
  extensionForMimeType,
  formatElapsed,
  releaseMediaStream,
  selectSupportedAudioMimeType,
} from '../utils/audioRecorder'

interface MultilingualVoiceEvalPanelProps {
  departments: Department[]
}

export const MultilingualVoiceEvalPanel: React.FC<MultilingualVoiceEvalPanelProps> = ({
  departments,
}) => {
  const [capabilities, setCapabilities] = useState<Awaited<ReturnType<typeof api.voiceEvalCapabilities>> | null>(null)
  const [report, setReport] = useState<Awaited<ReturnType<typeof api.voiceEvalReport>> | null>(null)

  // Reference labels ONLY — NEVER sent to Whisper as a forced language!
  const [refLang, setRefLang] = useState('ta')
  const [refTranscript, setRefTranscript] = useState('')
  const [refCategory, setRefCategory] = useState('')
  const [refDept, setRefDept] = useState('')
  const [conditionTag, setConditionTag] = useState('quiet')

  const [isRecording, setIsRecording] = useState(false)
  const [isEvaluating, setIsEvaluating] = useState(false)
  const [recSeconds, setRecSeconds] = useState(0)
  const [latestResult, setLatestResult] = useState<any | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const recRef = useRef<MediaRecorder | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<number | null>(null)
  const fileRef = useRef<HTMLInputElement | null>(null)

  const loadAll = async () => {
    try {
      const [cap, rep] = await Promise.all([
        api.voiceEvalCapabilities(),
        api.voiceEvalReport(),
      ])
      setCapabilities(cap)
      setReport(rep)
    } catch (err) {
      setNotice(`Failed to load speech evaluation data: ${(err as Error).message}`)
    }
  }

  useEffect(() => {
    loadAll()
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current)
      releaseMediaStream(streamRef.current)
    }
  }, [])

  const submitAudioForEval = async (blob: Blob, filename: string) => {
    if (!blob || blob.size < 256) {
      setNotice('Audio recording is empty or too short.')
      return
    }
    setIsEvaluating(true)
    setNotice('Running batch faster-whisper (auto-detect ONLY — reference language NOT forced) and computing WER/CER...')
    try {
      const fd = new FormData()
      fd.append('file', blob, filename)
      fd.append('reference_language', refLang)
      if (refTranscript.trim()) fd.append('reference_transcript', refTranscript.trim())
      if (refCategory) fd.append('reference_category', refCategory)
      if (refDept) fd.append('reference_department_code', refDept)
      fd.append('condition_tag', conditionTag)

      const res = await api.evaluateVoiceSample(fd)
      setLatestResult(res)
      setNotice(
        res.is_abstained
          ? `Recorded abstention (${res.stt_status}): ${res.details_json?.abstention_reason || 'Unclear audio'}`
          : `Evaluated in ${(res.processing_ms / 1000).toFixed(1)}s — Detected ${res.detected_language_name || res.detected_language} (${Math.round((res.language_probability || 0) * 100)}%)`
      )
      await loadAll()
    } catch (err) {
      setNotice(`Evaluation error: ${(err as Error).message}`)
    } finally {
      setIsEvaluating(false)
    }
  }

  const startRec = async () => {
    if (isRecording || isEvaluating) return
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setNotice('MediaRecorder unavailable in this browser. Upload a recorded audio file instead.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      chunksRef.current = []
      const mimeType = selectSupportedAudioMimeType()
      const rec = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream)
      rec.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data)
      }
      rec.onstop = async () => {
        if (timerRef.current) window.clearInterval(timerRef.current)
        const resolvedMime = rec.mimeType || mimeType || 'audio/webm'
        const ext = extensionForMimeType(resolvedMime)
        const captured = chunksRef.current.slice()
        chunksRef.current = []
        releaseMediaStream(streamRef.current)
        streamRef.current = null
        setIsRecording(false)
        setRecSeconds(0)
        await submitAudioForEval(new Blob(captured, { type: resolvedMime }), `speech_eval_${refLang}.${ext}`)
      }
      recRef.current = rec
      rec.start() // No timeslice: emits ONE clean complete container blob on stop()
      setIsRecording(true)
      setRecSeconds(0)
      timerRef.current = window.setInterval(() => setRecSeconds((s) => s + 1), 1000)
    } catch {
      releaseMediaStream(streamRef.current)
      streamRef.current = null
      setNotice('Microphone permission denied or unavailable.')
    }
  }

  const stopRec = () => {
    if (recRef.current && recRef.current.state === 'recording') {
      recRef.current.stop()
    }
  }

  const topCandidates: { code: string; name: string; probability: number }[] =
    latestResult?.details_json?.top_language_candidates || []
  const diag = latestResult?.details_json?.audio_diagnostics || {}

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="civic-card p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-[#142B4A] flex items-center gap-2">
              <Volume2 className="w-4 h-4 text-[#3976B9]" />
              Multilingual Voice Evaluation (13 Languages — Real Audio Only)
            </h3>
            <p className="text-xs text-slate-600 mt-0.5">
              Separate from typed classification metrics. Expected language & reference transcript are used <strong>solely for scoring</strong> and are <strong>never forced into Whisper</strong>.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {isRecording ? (
              <button onClick={stopRec} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-600 text-white text-xs font-semibold">
                <Square className="w-3.5 h-3.5 fill-current" /> Stop ({formatElapsed(recSeconds)})
              </button>
            ) : (
              <button onClick={startRec} disabled={isEvaluating} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#142B4A] text-white text-xs font-semibold disabled:opacity-60">
                <Mic className="w-3.5 h-3.5" /> Record Reference Clip
              </button>
            )}
            <button onClick={() => fileRef.current?.click()} disabled={isEvaluating || isRecording} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#EAF1F8] text-[#1D416B] border border-[#C3D5E8] text-xs font-semibold">
              <Upload className="w-3.5 h-3.5" /> Upload Audio
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="audio/*"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0]
                e.target.value = ''
                if (f) submitAudioForEval(f, f.name)
              }}
            />
          </div>
        </div>

        {/* Reference-only Labels */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="block font-semibold text-[#142B4A] mb-1">
              Reference Language (scoring only)
            </label>
            <select value={refLang} onChange={(e) => setRefLang(e.target.value)} className="w-full px-2.5 py-2 rounded-lg border border-[#CFC8B9] bg-white">
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.name}{l.code === 'or' ? ' (Unsupported by Whisper)' : ''}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-semibold text-[#142B4A] mb-1">Recording Condition</label>
            <select value={conditionTag} onChange={(e) => setConditionTag(e.target.value)} className="w-full px-2.5 py-2 rounded-lg border border-[#CFC8B9] bg-white">
              <option value="quiet">Quiet room (normal speed)</option>
              <option value="slow_speed">Slightly slower speed</option>
              <option value="fast_speed">Slightly faster speed</option>
              <option value="background_noise">Background noise</option>
              <option value="natural_pauses">Natural pauses (long)</option>
              <option value="code_mixed">Mixed-language / code-mix</option>
              <option value="regional_accent">Regional accent</option>
            </select>
          </div>
          <div>
            <label className="block font-semibold text-[#142B4A] mb-1">Expected Category (optional)</label>
            <select value={refCategory} onChange={(e) => setRefCategory(e.target.value)} className="w-full px-2.5 py-2 rounded-lg border border-[#CFC8B9] bg-white">
              <option value="">Not specified</option>
              {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-semibold text-[#142B4A] mb-1">Expected Department (optional)</label>
            <select value={refDept} onChange={(e) => setRefDept(e.target.value)} className="w-full px-2.5 py-2 rounded-lg border border-[#CFC8B9] bg-white">
              <option value="">Not specified</option>
              {departments.map((d) => (
                <option key={d.code} value={d.code}>{d.name}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Controlled 4-language real-mic benchmark presets (scoring reference only — never forced!) */}
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="font-semibold text-[#142B4A]">Quick reference presets (scoring only):</span>
          {[
            { code: 'en', label: 'EN Drainage', text: 'There is a drainage leak in our area.' },
            { code: 'te', label: 'TE Drainage', text: 'మా ప్రాంతంలో డ్రైనేజీ లీక్ అవుతోంది.' },
            { code: 'hi', label: 'HI Drainage', text: 'हमारे इलाके में नाली लीक हो रही है।' },
            { code: 'ta', label: 'TA Drainage', text: 'எங்கள் பகுதியில் வடிகால் கசிவு ஏற்படுகிறது.' },
          ].map((preset) => (
            <button
              key={preset.code}
              type="button"
              onClick={() => {
                setRefLang(preset.code)
                setRefTranscript(preset.text)
                setRefCategory('drainage')
                setRefDept('DRAINAGE')
              }}
              className="px-2 py-1 rounded border border-[#B8CBE0] bg-[#F5F9FD] text-[#1D416B] font-semibold hover:bg-[#EAF1F8]"
            >
              {preset.label}
            </button>
          ))}
        </div>

        <div className="text-xs">
          <label className="block font-semibold text-[#142B4A] mb-1">
            Independently Verified Reference Transcript (for WER / CER)
          </label>
          <textarea
            rows={2}
            value={refTranscript}
            onChange={(e) => setRefTranscript(e.target.value)}
            placeholder="Enter exact spoken sentence verified by a human listener to compute real WER & CER..."
            className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
          />
        </div>

        {notice && (
          <div className="p-2.5 rounded-lg bg-[#EAF1F8] border border-[#C3D5E8] text-xs text-[#1D416B]">
            {notice}
          </div>
        )}

        {/* Latest Real Audio Evaluation Result */}
        {latestResult && (
          <div className="p-4 rounded-xl bg-[#FAF7EF] border border-[#D4CEC0] space-y-2.5 text-xs">
            <div className="grid grid-cols-2 lg:grid-cols-6 gap-2">
              <div className="p-2 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10px] text-slate-500">STT Status</div>
                <div className="font-bold text-[#142B4A]">{latestResult.stt_status}</div>
              </div>
              <div className="p-2 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10px] text-slate-500">Detected Lang</div>
                <div className="font-bold text-[#1D416B]">
                  {latestResult.detected_language_name || '—'} ({Math.round((latestResult.language_probability || 0) * 100)}%)
                </div>
              </div>
              <div className="p-2 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10px] text-slate-500">WER</div>
                <div className="font-bold text-[#142B4A]">
                  {latestResult.wer !== null ? `${(latestResult.wer * 100).toFixed(1)}%` : 'N/A'}
                </div>
              </div>
              <div className="p-2 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10px] text-slate-500">CER</div>
                <div className="font-bold text-[#142B4A]">
                  {latestResult.cer !== null ? `${(latestResult.cer * 100).toFixed(1)}%` : 'N/A'}
                </div>
              </div>
              <div className="p-2 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10px] text-slate-500">Native Script</div>
                <div className="font-bold">
                  {latestResult.native_script_match === null
                    ? '—'
                    : latestResult.native_script_match
                      ? <span className="text-emerald-700 inline-flex items-center gap-1"><CheckCircle2 className="w-3 h-3" /> Yes</span>
                      : <span className="text-red-700 inline-flex items-center gap-1"><XCircle className="w-3 h-3" /> No</span>}
                </div>
              </div>
              <div className="p-2 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10px] text-slate-500">Category / Dept</div>
                <div className="font-bold text-[#142B4A] truncate">
                  {latestResult.predicted_category_label || '—'}
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              <div className="p-2.5 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10px] text-slate-500 font-semibold">Reference Transcript</div>
                <div>{latestResult.reference_transcript || <em>Not provided</em>}</div>
              </div>
              <div className="p-2.5 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10px] text-slate-500 font-semibold">Actual Whisper Transcript</div>
                <div>{latestResult.actual_transcript || <em>(abstained — no fabricated text)</em>}</div>
              </div>
            </div>

            {topCandidates.length > 0 && (
              <div className="text-[11px] text-slate-600">
                <strong>Top-3 spoken candidates:</strong>{' '}
                {topCandidates.map((c) => `${c.name} (${Math.round(c.probability * 100)}%)`).join(' · ')}
              </div>
            )}

            {diag.input_sample_rate && (
              <div className="text-[10.5px] text-slate-500">
                Audio diagnostics: {diag.codec} · {diag.input_sample_rate}Hz/{diag.input_channels}ch → 16kHz mono · RMS {diag.rms_dbfs} dBFS · Peak {diag.peak_amplitude} · Normalized: {diag.normalization_applied ? `Yes (+${diag.gain_db} dB)` : 'No'} · Time: {(latestResult.processing_ms / 1000).toFixed(2)}s
              </div>
            )}
          </div>
        )}
      </div>

      {/* 13-Language Honest Speech Report */}
      <div className="civic-card overflow-hidden">
        <div className="px-5 py-3 border-b border-[#E3DDD0] flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 className="text-sm font-bold text-[#142B4A]">
              13-Language Speech Performance Report
            </h4>
            <p className="text-[11px] text-slate-500">
              {report?.disclaimer || 'Loading real speech evaluation metrics...'}
            </p>
          </div>
          <span className="text-xs font-semibold text-[#1D416B]">
            {report?.total_real_voice_samples ?? 0} real audio run(s) · {report?.evaluated_languages_count ?? 0}/13 languages evaluated
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#EAF1F8] text-[#1D416B] font-semibold">
              <tr>
                <th className="px-3 py-2">Language</th>
                <th className="px-3 py-2">Whisper Small</th>
                <th className="px-3 py-2">Eval Status</th>
                <th className="px-3 py-2">Samples</th>
                <th className="px-3 py-2">Lang Acc</th>
                <th className="px-3 py-2">Avg WER</th>
                <th className="px-3 py-2">Avg CER</th>
                <th className="px-3 py-2">Script Match</th>
                <th className="px-3 py-2">Unclear %</th>
                <th className="px-3 py-2">Post-STT Cat</th>
                <th className="px-3 py-2">Avg Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EAE5D8]">
              {(report?.per_language || []).map((row) => (
                <tr key={row.code} className={row.code === 'or' ? 'bg-amber-50/60' : ''}>
                  <td className="px-3 py-2 font-semibold text-[#142B4A]">{row.name} ({row.code})</td>
                  <td className="px-3 py-2">
                    {row.whisper_tokenizer_support ? (
                      <span className="capitalize text-[11px] text-slate-700">{row.expected_tier_on_small.replace('_', ' ')}</span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[10.5px] font-bold text-amber-900">
                        <AlertTriangle className="w-3 h-3" /> Unsupported
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                      row.status === 'EVALUATED'
                        ? 'bg-emerald-100 text-emerald-900'
                        : row.status === 'UNSUPPORTED BY WHISPER'
                          ? 'bg-amber-200 text-amber-950'
                          : 'bg-stone-100 text-stone-600'
                    }`}>
                      {row.status}
                    </span>
                  </td>
                  <td className="px-3 py-2 font-mono">{row.sample_count}</td>
                  <td className="px-3 py-2">{row.lang_detection_accuracy !== null ? `${row.lang_detection_accuracy}%` : '—'}</td>
                  <td className="px-3 py-2">{row.avg_wer !== null ? `${(row.avg_wer * 100).toFixed(1)}%` : '—'}</td>
                  <td className="px-3 py-2">{row.avg_cer !== null ? `${(row.avg_cer * 100).toFixed(1)}%` : '—'}</td>
                  <td className="px-3 py-2">{row.native_script_rate !== null ? `${row.native_script_rate}%` : '—'}</td>
                  <td className="px-3 py-2">{row.unclear_audio_rate !== null ? `${row.unclear_audio_rate}%` : '—'}</td>
                  <td className="px-3 py-2">{row.post_stt_category_accuracy !== null ? `${row.post_stt_category_accuracy}%` : '—'}</td>
                  <td className="px-3 py-2 font-mono">{row.avg_processing_ms !== null ? `${row.avg_processing_ms} ms` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Model Comparison Matrix */}
      {capabilities && (
        <div className="civic-card overflow-hidden">
          <div className="px-5 py-3 border-b border-[#E3DDD0]">
            <h4 className="text-sm font-bold text-[#142B4A]">
              Local / Offline Multilingual STT Model Comparison
            </h4>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#EAF1F8] text-[#1D416B] font-semibold">
                <tr>
                  <th className="px-3 py-2">Model</th>
                  <th className="px-3 py-2">Indian Languages</th>
                  <th className="px-3 py-2">Relative Accuracy</th>
                  <th className="px-3 py-2">RAM / CPU</th>
                  <th className="px-3 py-2">Speed</th>
                  <th className="px-3 py-2">Disk Size</th>
                  <th className="px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAE5D8]">
                {capabilities.model_comparison.map((m) => (
                  <tr key={m.model}>
                    <td className="px-3 py-2 font-semibold text-[#142B4A]">{m.model}</td>
                    <td className="px-3 py-2">{m.indian_language_support}</td>
                    <td className="px-3 py-2">{m.relative_accuracy}</td>
                    <td className="px-3 py-2">{m.ram_cpu_requirements}</td>
                    <td className="px-3 py-2">{m.speed_short_clip_cpu}</td>
                    <td className="px-3 py-2 font-mono">{m.disk_size}</td>
                    <td className="px-3 py-2 font-mono text-[10px]">{m.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Recent Real Audio Runs */}
      {report && report.recent_results.length > 0 && (
        <div className="civic-card overflow-hidden">
          <div className="px-5 py-3 border-b border-[#E3DDD0]">
            <h4 className="text-sm font-bold text-[#142B4A]">Saved Real Audio Evaluation History</h4>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#EAF1F8] text-[#1D416B] font-semibold">
                <tr>
                  <th className="px-3 py-2">Ref / Det</th>
                  <th className="px-3 py-2">Condition</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">WER / CER</th>
                  <th className="px-3 py-2">Transcript</th>
                  <th className="px-3 py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAE5D8]">
                {report.recent_results.map((r) => (
                  <tr key={r.id}>
                    <td className="px-3 py-2 font-mono">{r.reference_language} / <strong>{r.detected_language || '—'}</strong></td>
                    <td className="px-3 py-2">{r.condition_tag}</td>
                    <td className="px-3 py-2">{r.stt_status}</td>
                    <td className="px-3 py-2 font-mono">
                      {r.wer !== null ? `${(r.wer * 100).toFixed(1)}%` : '—'} / {r.cer !== null ? `${(r.cer * 100).toFixed(1)}%` : '—'}
                    </td>
                    <td className="px-3 py-2 max-w-xs truncate">{r.actual_transcript || '(abstained)'}</td>
                    <td className="px-3 py-2 text-right">
                      <button
                        onClick={async () => {
                          await api.deleteVoiceEvalResult(r.id)
                          await loadAll()
                        }}
                        className="text-red-700 hover:text-red-900"
                        title="Delete result"
                      >
                        <Trash2 className="w-3.5 h-3.5 inline" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
