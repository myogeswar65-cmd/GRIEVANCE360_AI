import React, { useEffect, useRef, useState } from 'react'
import {
  CheckCircle2,
  FlaskConical,
  Mic,
  MicOff,
  Play,
  Plus,
  Trash2,
  Upload,
  XCircle,
  AlertTriangle,
} from 'lucide-react'
import { api } from '../api/client'
import {
  CATEGORY_LABELS,
  SUPPORTED_LANGUAGES,
  formatLanguageLabel,
  type AITestCase,
  type Department,
  type EvaluationResultRow,
  type EvaluationRun,
  type VoiceEngineStatus,
} from '../types/grievance'
import {
  MAX_UPLOAD_BYTES,
  MIN_AUDIO_BYTES,
  extensionForMimeType,
  formatElapsed,
  releaseMediaStream,
  selectSupportedAudioMimeType,
} from '../utils/audioRecorder'
import { MultilingualVoiceEvalPanel } from '../components/MultilingualVoiceEvalPanel'

interface AIClassificationTestingProps {
  departments: Department[]
}

export const AIClassificationTesting: React.FC<AIClassificationTestingProps> = ({
  departments,
}) => {
  const [cases, setCases] = useState<AITestCase[]>([])
  const [latestRun, setLatestRun] = useState<EvaluationRun | null>(null)
  const [voiceStatus, setVoiceStatus] = useState<VoiceEngineStatus | null>(null)
  const [runningBatch, setRunningBatch] = useState(false)

  // Live tester state (typed / voice / audio file upload)
  const [testText, setTestText] = useState('')
  const [expLang, setExpLang] = useState('')
  const [expCat, setExpCat] = useState('')
  const [expDept, setExpDept] = useState('')
  const [inputMode, setInputMode] = useState<'text' | 'voice'>('text')
  const [spokenLang, setSpokenLang] = useState<string | null>(null)
  const [spokenProb, setSpokenProb] = useState<number | null>(null)
  const [transStatus, setTransStatus] = useState<string | null>(null)
  const [singleResult, setSingleResult] = useState<EvaluationResultRow | null>(null)
  const [singleNotice, setSingleNotice] = useState<string | null>(null)
  const [isRecording, setIsRecording] = useState(false)
  const [isTranscribing, setIsTranscribing] = useState(false)
  const [recSec, setRecSec] = useState(0)
  const recorderRef = useRef<MediaRecorder | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<number | null>(null)
  const fileRef = useRef<HTMLInputElement | null>(null)

  // Add test case form
  const [showAddForm, setShowAddForm] = useState(false)
  const [newText, setNewText] = useState('')
  const [newLang, setNewLang] = useState('te')
  const [newCat, setNewCat] = useState('railways')
  const [newDept, setNewDept] = useState('RAILWAYS')
  const [newNotes, setNewNotes] = useState('')
  const [filterCat, setFilterCat] = useState('')
  const [error, setError] = useState<string | null>(null)

  const loadData = async () => {
    try {
      const [c, run, vs] = await Promise.all([
        api.listTestCases(),
        api.latestEvaluationRun(),
        api.voiceStatus(),
      ])
      setCases(c)
      setLatestRun(run)
      setVoiceStatus(vs)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  useEffect(() => {
    loadData()
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current)
      streamRef.current?.getTracks().forEach((t) => t.stop())
    }
  }, [])

  const evaluateTextNow = async (
    textVal: string,
    mode: 'text' | 'voice',
    sLang: string | null,
    sProb: number | null,
    tStatus: string | null
  ) => {
    if (textVal.trim().length < 3) return
    setError(null)
    try {
      const res = await api.evaluateSingle({
        text: textVal.trim(),
        input_mode: mode,
        expected_language: expLang || undefined,
        expected_category: expCat || undefined,
        expected_department_code: expDept || undefined,
        spoken_language: sLang,
        spoken_language_probability: sProb,
        transcription_status: tStatus,
      })
      setSingleResult(res)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  const processAudio = async (blob: Blob, filename: string) => {
    if (!blob || blob.size < MIN_AUDIO_BYTES) {
      setSingleNotice('Recording is empty or too short. Please record clearly or upload a valid audio file.')
      return
    }
    if (blob.size > MAX_UPLOAD_BYTES) {
      setSingleNotice('Audio file exceeds the 25 MB limit.')
      return
    }
    setIsTranscribing(true)
    setSingleNotice('Uploading complete recording to Faster-Whisper (batch mode, auto language detection)...')
    setSingleResult(null)
    try {
      const res = await api.transcribeAudio(blob, filename, 'en')
      setTransStatus(res.status)
      if (res.is_abstained || !res.transcript) {
        setSingleNotice(`Abstained (${res.status}): ${res.abstention_reason || 'Unclear audio.'}`)
        return
      }
      setTestText(res.transcript)
      setInputMode('voice')
      setSpokenLang(res.language || res.spoken_language || null)
      setSpokenProb(null)
      setSingleNotice(
        `Transcribed via ${res.engine} · Language: ${res.language_name || res.language || 'en'}`
      )
      await evaluateTextNow(
        res.transcript,
        'voice',
        res.language || res.spoken_language || null,
        null,
        res.status
      )
    } catch (err) {
      setSingleNotice(`Audio transcription error: ${(err as Error).message}`)
    } finally {
      setIsTranscribing(false)
    }
  }

  const startRec = async () => {
    if (isRecording || isTranscribing) return
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setSingleNotice('MediaRecorder unavailable in this browser. Upload an audio file or run typed tests.')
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
        setRecSec(0)
        await processAudio(new Blob(captured, { type: resolvedMime }), `eval_recording.${ext}`)
      }
      recorderRef.current = rec
      rec.start() // No timeslice: emits ONE clean complete container blob on stop()
      setIsRecording(true)
      setRecSec(0)
      timerRef.current = window.setInterval(() => setRecSec((s) => s + 1), 1000)
    } catch {
      releaseMediaStream(streamRef.current)
      streamRef.current = null
      setSingleNotice('Microphone access denied or unavailable.')
    }
  }

  const stopRec = () => {
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop()
    }
  }

  const handleRunFullEval = async () => {
    setRunningBatch(true)
    setError(null)
    try {
      const run = await api.runEvaluation()
      setLatestRun(run)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setRunningBatch(false)
    }
  }

  const handleAddCase = async (e: React.FormEvent) => {
    e.preventDefault()
    if (newText.trim().length < 4) return
    try {
      await api.createTestCase({
        text: newText.trim(),
        expected_language: newLang,
        expected_category: newCat,
        expected_department_code: newDept,
        notes: newNotes.trim() || undefined,
      })
      setNewText('')
      setNewNotes('')
      setShowAddForm(false)
      await loadData()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  const handleDeleteCase = async (id: number) => {
    await api.deleteTestCase(id)
    await loadData()
  }

  const displayedResults = (latestRun?.results_json || []).filter((r) =>
    filterCat ? r.expected_category === filterCat : true
  )

  const confusionCats = latestRun
    ? Object.keys(latestRun.metrics_json.confusion_matrix || {})
    : []

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="civic-card p-5 flex flex-wrap items-center justify-between gap-4 bg-[#142B4A] text-white border-0">
        <div className="space-y-1 max-w-2xl">
          <div className="flex items-center gap-2">
            <FlaskConical className="w-5 h-5 text-[#86B3E3]" />
            <h3 className="text-base font-bold">AI Classification Testing & Evaluation</h3>
          </div>
          <p className="text-xs text-[#C7D9EB]">
            All metrics below are computed from actual labelled test executions — zero fabricated values.
            Supports microphone voice tests, audio file uploads, typed tests, and full 16-category regression runs.
          </p>
        </div>
        <button
          onClick={handleRunFullEval}
          disabled={runningBatch}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-[#3976B9] text-white text-xs font-semibold hover:bg-[#2F66A3] disabled:opacity-60"
        >
          <Play className="w-3.5 h-3.5" />
          {runningBatch ? 'Running Evaluation...' : `Run Full Evaluation (${cases.length} cases)`}
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800">
          {error}
        </div>
      )}

      {/* Interactive Live Tester (Voice / Audio File / Typed) */}
      <div className="civic-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 className="text-sm font-bold text-[#142B4A]">
              Live Single-Case Tester (Voice · Audio Upload · Typed)
            </h4>
            <p className="text-xs text-slate-500">
              STT Engine: {voiceStatus?.installed ? `faster-whisper (${voiceStatus.model_size}, auto-detect ON)` : 'faster-whisper not installed locally'}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={isRecording ? stopRec : startRec}
              disabled={isTranscribing}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold ${
                isRecording ? 'bg-red-600 text-white' : 'bg-[#142B4A] text-white hover:bg-[#1D416B]'
              }`}
            >
              {isRecording ? <><MicOff className="w-3.5 h-3.5" /> Stop ({formatElapsed(recSec)})</> : <><Mic className="w-3.5 h-3.5" /> Test Microphone</>}
            </button>
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              disabled={isTranscribing}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#EAF1F8] text-[#1D416B] border border-[#C3D5E8]"
            >
              <Upload className="w-3.5 h-3.5" /> Upload Audio
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="audio/*"
              onChange={(e) => {
                const f = e.target.files?.[0]
                e.target.value = ''
                if (f) processAudio(f, f.name)
              }}
              className="hidden"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div>
            <label className="block font-semibold mb-1 text-slate-600">Expected Language (Optional)</label>
            <select value={expLang} onChange={(e) => setExpLang(e.target.value)} className="w-full px-2.5 py-2 rounded-lg border border-[#CFC8B9] bg-white">
              <option value="">Not specified</option>
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>{l.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-semibold mb-1 text-slate-600">Expected Category (Optional)</label>
            <select value={expCat} onChange={(e) => setExpCat(e.target.value)} className="w-full px-2.5 py-2 rounded-lg border border-[#CFC8B9] bg-white">
              <option value="">Not specified</option>
              {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-semibold mb-1 text-slate-600">Expected Department (Optional)</label>
            <select value={expDept} onChange={(e) => setExpDept(e.target.value)} className="w-full px-2.5 py-2 rounded-lg border border-[#CFC8B9] bg-white">
              <option value="">Not specified</option>
              {departments.map((d) => (
                <option key={d.code} value={d.code}>{d.name}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2">
          <textarea
            rows={2}
            value={testText}
            onChange={(e) => {
              setTestText(e.target.value)
              setInputMode('text')
            }}
            placeholder="Type a complaint in any of the 13 supported languages, or record/upload audio above..."
            className="flex-1 px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
          />
          <button
            type="button"
            onClick={() => evaluateTextNow(testText, inputMode, spokenLang, spokenProb, transStatus)}
            disabled={testText.trim().length < 3}
            className="px-4 py-2 rounded-lg bg-[#3976B9] text-white text-xs font-semibold hover:bg-[#2E64A0] disabled:opacity-50 shrink-0"
          >
            Evaluate Case
          </button>
        </div>

        {singleNotice && (
          <div className="p-2.5 rounded-lg bg-[#EAF1F8] border border-[#C3D5E8] text-xs text-[#1D416B]">
            {singleNotice}
          </div>
        )}

        {singleResult && (
          <div className="p-4 rounded-xl bg-[#FAF7EF] border border-[#D4CEC0] space-y-2.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-[#142B4A]">Live Evaluation Result</span>
              <span className="font-mono text-[11px] text-slate-600">
                Processing: {singleResult.processing_ms} ms · Mode: {singleResult.input_mode}
              </span>
            </div>
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-2.5">
              <div className="p-2.5 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10.5px] text-slate-500">Detected Language</div>
                <div className="font-bold text-[#142B4A]">{formatLanguageLabel(singleResult.detected_language)}</div>
                {singleResult.language_correct !== null && (
                  <div className={singleResult.language_correct ? 'text-emerald-700 font-semibold' : 'text-red-700 font-semibold'}>
                    {singleResult.language_correct ? '✓ Correct' : '✗ Incorrect'}
                  </div>
                )}
              </div>
              <div className="p-2.5 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10.5px] text-slate-500">Predicted Category</div>
                <div className="font-bold text-[#1D416B]">{singleResult.predicted_category_label}</div>
                {singleResult.category_correct !== null && (
                  <div className={singleResult.category_correct ? 'text-emerald-700 font-semibold' : 'text-red-700 font-semibold'}>
                    {singleResult.category_correct ? '✓ Correct' : `✗ Exp: ${CATEGORY_LABELS[singleResult.expected_category || ''] || singleResult.expected_category}`}
                  </div>
                )}
              </div>
              <div className="p-2.5 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10.5px] text-slate-500">Recommended Authority</div>
                <div className="font-bold text-[#142B4A] leading-tight">{singleResult.recommended_department_name}</div>
                {singleResult.department_correct !== null && (
                  <div className={singleResult.department_correct ? 'text-emerald-700 font-semibold' : 'text-red-700 font-semibold'}>
                    {singleResult.department_correct ? '✓ Correct' : `✗ Exp: ${singleResult.expected_department_code}`}
                  </div>
                )}
              </div>
              <div className="p-2.5 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10.5px] text-slate-500">Confidence (vs Priority)</div>
                <div className="font-bold text-[#142B4A]">
                  {Math.round(singleResult.classification_confidence * 100)}%
                </div>
                <div className="text-[10.5px] text-slate-500">
                  Priority: {singleResult.priority_level} ({Math.round(singleResult.priority_score)})
                </div>
              </div>
              <div className="p-2.5 rounded bg-white border border-[#DDD7C9]">
                <div className="text-[10.5px] text-slate-500">Safeguard Status</div>
                {singleResult.needs_manual_review ? (
                  <div className="font-bold text-amber-800 flex items-center gap-1"><AlertTriangle className="w-3 h-3" /> Manual Review</div>
                ) : singleResult.needs_manual_routing_review ? (
                  <div className="font-bold text-orange-800">Routing Review</div>
                ) : (
                  <div className="font-bold text-emerald-700">Auto-Ready</div>
                )}
              </div>
            </div>
            <div className="text-slate-700">
              <strong>Original Transcript:</strong> {singleResult.text}
            </div>
            <div className="text-slate-600">
              <strong>Reason:</strong> {singleResult.reason}
              {singleResult.manual_routing_reason ? ` · ${singleResult.manual_routing_reason}` : ''}
            </div>
          </div>
        )}
      </div>

      {/* Real Computed Evaluation Metrics */}
      {latestRun && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
            {[
              { label: 'Overall Category Accuracy', value: `${latestRun.category_accuracy}%`, tone: 'text-emerald-800' },
              { label: 'Language Detection Accuracy', value: `${latestRun.language_accuracy}%`, tone: 'text-[#1D416B]' },
              { label: 'Dept. Routing Accuracy', value: `${latestRun.department_accuracy}%`, tone: 'text-[#142B4A]' },
              { label: 'Avg Processing Time', value: `${latestRun.avg_processing_ms} ms`, tone: 'text-[#142B4A]' },
              { label: 'Low-Confidence Rate (<65%)', value: `${latestRun.low_confidence_rate}%`, tone: 'text-amber-700' },
              { label: 'Manual Review Rate', value: `${latestRun.manual_review_rate}%`, tone: 'text-orange-700' },
              { label: 'Voice STT Success Rate', value: latestRun.voice_success_rate !== null ? `${latestRun.voice_success_rate}%` : 'N/A (0 voice)', tone: 'text-slate-700' },
              { label: 'Labelled Cases Executed', value: latestRun.total_cases, tone: 'text-[#142B4A]' },
            ].map((m) => (
              <div key={m.label} className="civic-card p-4">
                <div className="text-[11px] font-semibold text-slate-600">{m.label}</div>
                <div className={`text-xl font-bold mt-1 ${m.tone}`}>{m.value}</div>
              </div>
            ))}
          </div>

          <p className="text-[11px] text-slate-600">
            <strong>Engine:</strong> {latestRun.engine_name} · <strong>Last run:</strong>{' '}
            {latestRun.created_at ? new Date(latestRun.created_at).toLocaleString() : '—'} ·{' '}
            {latestRun.metrics_json.voice_note}
          </p>

          {/* Per-Category & Per-Language Accuracy */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="civic-card p-5 space-y-2.5">
              <h4 className="text-sm font-bold text-[#142B4A]">Per-Category Accuracy</h4>
              {latestRun.metrics_json.per_category_accuracy.map((row) => (
                <div key={row.category} className="text-xs space-y-1">
                  <div className="flex justify-between">
                    <span className="font-medium text-[#142B4A]">{row.label}</span>
                    <span className="font-bold">{row.correct}/{row.total} ({row.accuracy}%)</span>
                  </div>
                  <div className="h-2 rounded-full bg-stone-200 overflow-hidden">
                    <div className={`h-full rounded-full ${row.accuracy >= 80 ? 'bg-emerald-600' : row.accuracy >= 50 ? 'bg-amber-500' : 'bg-red-600'}`} style={{ width: `${row.accuracy}%` }} />
                  </div>
                </div>
              ))}
            </div>

            <div className="civic-card p-5 space-y-2.5">
              <h4 className="text-sm font-bold text-[#142B4A]">Per-Language Accuracy</h4>
              {latestRun.metrics_json.per_language_accuracy.map((row) => (
                <div key={row.language} className="text-xs space-y-1">
                  <div className="flex justify-between">
                    <span className="font-medium text-[#142B4A]">{row.name} ({row.language})</span>
                    <span className="font-bold">{row.correct}/{row.total} ({row.accuracy}%)</span>
                  </div>
                  <div className="h-2 rounded-full bg-stone-200 overflow-hidden">
                    <div className={`h-full rounded-full ${row.accuracy >= 80 ? 'bg-[#3976B9]' : row.accuracy >= 50 ? 'bg-amber-500' : 'bg-red-600'}`} style={{ width: `${row.accuracy}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Confusion Matrix */}
          {confusionCats.length > 0 && (
            <div className="civic-card p-5 space-y-3 overflow-x-auto">
              <h4 className="text-sm font-bold text-[#142B4A]">Confusion Matrix (Rows = Expected, Cols = Predicted)</h4>
              <table className="text-[11px] border-collapse">
                <thead>
                  <tr>
                    <th className="p-1.5 border border-[#DDD7C9] bg-[#EAF1F8] text-left">Expected \ Pred</th>
                    {confusionCats.map((c) => (
                      <th key={c} className="p-1.5 border border-[#DDD7C9] bg-[#EAF1F8] font-mono">
                        {c.slice(0, 6)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {confusionCats.map((exp) => (
                    <tr key={exp}>
                      <td className="p-1.5 border border-[#DDD7C9] font-semibold bg-[#FAF7EF] whitespace-nowrap">
                        {CATEGORY_LABELS[exp] || exp}
                      </td>
                      {confusionCats.map((pred) => {
                        const val = latestRun.metrics_json.confusion_matrix[exp]?.[pred] || 0
                        const isDiag = exp === pred
                        return (
                          <td
                            key={pred}
                            className={`p-1.5 border border-[#DDD7C9] text-center font-mono ${
                              val === 0
                                ? 'text-slate-300'
                                : isDiag
                                  ? 'bg-emerald-100 text-emerald-900 font-bold'
                                  : 'bg-red-100 text-red-900 font-bold'
                            }`}
                          >
                            {val}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Detailed Per-Case Results */}
          <div className="civic-card overflow-hidden">
            <div className="px-5 py-3 border-b border-[#E3DDD0] flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-bold text-[#142B4A]">
                Evaluation Results ({displayedResults.length})
              </h4>
              <select value={filterCat} onChange={(e) => setFilterCat(e.target.value)} className="px-2.5 py-1.5 rounded border border-[#CFC8B9] bg-white text-xs">
                <option value="">All Categories</option>
                {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
            <div className="overflow-x-auto max-h-[420px]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#EAF1F8] text-[#1D416B] font-semibold sticky top-0">
                  <tr>
                    <th className="px-3 py-2">Code</th>
                    <th className="px-3 py-2">Lang (Exp/Det)</th>
                    <th className="px-3 py-2">Category (Exp / Pred)</th>
                    <th className="px-3 py-2">Dept (Exp / Pred)</th>
                    <th className="px-3 py-2">Conf</th>
                    <th className="px-3 py-2">Time</th>
                    <th className="px-3 py-2">Result</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EAE5D8]">
                  {displayedResults.map((r, i) => {
                    const ok = r.category_correct && r.department_correct && r.language_correct
                    return (
                      <tr key={r.case_code || i} className={ok ? '' : 'bg-red-50/40'}>
                        <td className="px-3 py-2 font-mono font-semibold text-[#142B4A]">{r.case_code || `#${i + 1}`}</td>
                        <td className="px-3 py-2 font-mono">{r.expected_language} / <strong>{r.detected_language}</strong></td>
                        <td className="px-3 py-2">{r.expected_category} / <strong>{r.predicted_category}</strong></td>
                        <td className="px-3 py-2 text-[11px]">{r.expected_department_code} / <strong>{r.recommended_department_code}</strong></td>
                        <td className="px-3 py-2">{Math.round(r.classification_confidence * 100)}%</td>
                        <td className="px-3 py-2 font-mono text-[11px]">{r.processing_ms} ms</td>
                        <td className="px-3 py-2">
                          {ok ? (
                            <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold"><CheckCircle2 className="w-3.5 h-3.5" /> Correct</span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-red-700 font-semibold"><XCircle className="w-3.5 h-3.5" /> Incorrect</span>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Admin Test Dataset Manager */}
      <div className="civic-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 className="text-sm font-bold text-[#142B4A]">
              Labelled Test Dataset ({cases.length} cases)
            </h4>
            <p className="text-xs text-slate-500">
              Add custom cases or remove entries, then rerun evaluation to track model accuracy.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowAddForm((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#142B4A] text-white"
          >
            <Plus className="w-3.5 h-3.5" /> Add Test Case
          </button>
        </div>

        {showAddForm && (
          <form onSubmit={handleAddCase} className="p-4 rounded-lg bg-[#FAF7EF] border border-[#DDD7C9] space-y-3 text-xs">
            <textarea
              rows={2}
              required
              value={newText}
              onChange={(e) => setNewText(e.target.value)}
              placeholder="Enter labelled complaint text..."
              className="w-full px-3 py-2 rounded border border-[#CFC8B9] bg-white text-sm"
            />
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <select value={newLang} onChange={(e) => setNewLang(e.target.value)} className="px-2.5 py-2 rounded border border-[#CFC8B9] bg-white">
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>{l.name}</option>
                ))}
              </select>
              <select value={newCat} onChange={(e) => setNewCat(e.target.value)} className="px-2.5 py-2 rounded border border-[#CFC8B9] bg-white">
                {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
              <select value={newDept} onChange={(e) => setNewDept(e.target.value)} className="px-2.5 py-2 rounded border border-[#CFC8B9] bg-white">
                {departments.map((d) => (
                  <option key={d.code} value={d.code}>{d.name}</option>
                ))}
              </select>
            </div>
            <div className="flex gap-2">
              <input value={newNotes} onChange={(e) => setNewNotes(e.target.value)} placeholder="Notes (optional)" className="flex-1 px-2.5 py-1.5 rounded border border-[#CFC8B9] bg-white" />
              <button type="submit" className="px-4 py-1.5 rounded bg-[#3976B9] text-white font-semibold">Save Case</button>
            </div>
          </form>
        )}

        <div className="overflow-x-auto max-h-[280px]">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#EAF1F8] text-[#1D416B] font-semibold sticky top-0">
              <tr>
                <th className="px-3 py-2">Code</th>
                <th className="px-3 py-2">Lang</th>
                <th className="px-3 py-2">Expected Cat / Dept</th>
                <th className="px-3 py-2">Complaint Text</th>
                <th className="px-3 py-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EAE5D8]">
              {cases.map((tc) => (
                <tr key={tc.id}>
                  <td className="px-3 py-2 font-mono whitespace-nowrap">{tc.case_code}</td>
                  <td className="px-3 py-2 font-mono">{tc.expected_language}</td>
                  <td className="px-3 py-2 whitespace-nowrap">{tc.expected_category} → {tc.expected_department_code}</td>
                  <td className="px-3 py-2 max-w-md truncate">{tc.text}</td>
                  <td className="px-3 py-2 text-right">
                    <button onClick={() => handleDeleteCase(tc.id)} className="text-red-700 hover:text-red-900" title="Remove test case">
                      <Trash2 className="w-3.5 h-3.5 inline" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Dedicated 13-Language Real Voice Evaluation Section */}
      <MultilingualVoiceEvalPanel departments={departments} />
    </div>
  )
}
