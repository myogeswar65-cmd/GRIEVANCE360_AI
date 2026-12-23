import React, { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Eye,
  MessageSquare,
  Mic,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Square,
  Upload,
} from 'lucide-react'
import { api } from '../api/client'
import {
  CATEGORY_LABELS,
  VOICE_LANGUAGES,
  formatLanguageLabel,
  type GrievanceCategory,
  type GrievanceDetail,
  type GrievancePreview,
  type VoiceEngineStatus,
  type VoiceLanguageCode,
  type VoiceTranscriptionResult,
} from '../types/grievance'
import { MvpEngineTag, PriorityBadge, StatusBadge } from '../components/StatusBadge'
import { PriorityVsConfidence } from '../components/PriorityVsConfidence'
import type { PageKey } from '../components/Layout'
import {
  MAX_RECORDING_SECONDS,
  MAX_UPLOAD_BYTES,
  MAX_UPLOAD_MB,
  MIN_AUDIO_BYTES,
  extensionForMimeType,
  formatElapsed,
  releaseMediaStream,
  selectSupportedAudioMimeType,
} from '../utils/audioRecorder'

interface CitizenSubmissionProps {
  onSubmitted: (detail: GrievanceDetail) => void
  onNavigate: (page: PageKey) => void
}

type VoicePhase =
  | 'idle'
  | 'recording'
  | 'finalizing'
  | 'transcribing_and_analyzing'
  | 'ready'
  | 'error'

const LOCALITY_SUGGESTIONS = [
  'Kukatpally',
  'Ameerpet',
  'Dilsukhnagar',
  'Madhapur',
  'Banjara Hills',
  'Secunderabad',
  'LB Nagar',
  'Mehdipatnam',
  'Gachibowli',
  'Begumpet',
  'Miyapur',
  'Uppal',
]

export const CitizenSubmission: React.FC<CitizenSubmissionProps> = ({
  onSubmitted,
  onNavigate,
}) => {
  const [citizenName, setCitizenName] = useState('')
  const [citizenContact, setCitizenContact] = useState('')
  const [category, setCategory] = useState<GrievanceCategory | ''>('')
  const [locality, setLocality] = useState('Kukatpally')
  const [ward, setWard] = useState('Ward 114')
  const [landmark, setLandmark] = useState('')
  const [durationHours, setDurationHours] = useState<string>('')
  const [description, setDescription] = useState('')
  const [inputMode, setInputMode] = useState<'text' | 'voice'>('text')

  // Explicit 3-language voice selection: Telugu (te) | Hindi (hi) | English (en)
  const [selectedVoiceLang, setSelectedVoiceLang] = useState<VoiceLanguageCode>('te')
  const [spokenLanguage, setSpokenLanguage] = useState<string | null>(null)
  const [transcriptionLanguage, setTranscriptionLanguage] = useState<string | null>(null)
  const [voiceResult, setVoiceResult] = useState<VoiceTranscriptionResult | null>(null)
  const [voiceStatus, setVoiceStatus] = useState<VoiceEngineStatus | null>(null)
  const [lastProcessingMs, setLastProcessingMs] = useState<number | null>(null)

  // Strict batch MediaRecorder state machine (NO live captions, NO interim transcripts)
  const [voicePhase, setVoicePhase] = useState<VoicePhase>('idle')
  const [recordingSeconds, setRecordingSeconds] = useState(0)
  const [voiceNotice, setVoiceNotice] = useState<{
    type: 'info' | 'warn' | 'err'
    text: string
  } | null>(null)
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<number | null>(null)
  const recordingLockRef = useRef(false)
  const interruptedRef = useRef(false)
  const submitLockRef = useRef(false)
  const voiceRequestIdRef = useRef(0)
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  // Consolidated pre-submission AI analysis (populated automatically after batch voice processing)
  const [preview, setPreview] = useState<GrievancePreview | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [analysisStale, setAnalysisStale] = useState(false)

  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [receipt, setReceipt] = useState<GrievanceDetail | null>(null)

  // Tracking lookup & citizen feedback
  const [trackQuery, setTrackQuery] = useState('')
  const [trackResult, setTrackResult] = useState<GrievanceDetail | null>(null)
  const [trackError, setTrackError] = useState<string | null>(null)
  const [fbRating, setFbRating] = useState(2)
  const [fbSatisfied, setFbSatisfied] = useState(false)
  const [fbComment, setFbComment] = useState('')
  const [fbAction, setFbAction] = useState<'NONE' | 'REOPEN' | 'ESCALATE'>('NONE')
  const [fbMessage, setFbMessage] = useState<string | null>(null)

  const maxRecSeconds = Math.min(
    MAX_RECORDING_SECONDS,
    voiceStatus?.max_duration_seconds || MAX_RECORDING_SECONDS
  )
  const maxUploadMb = voiceStatus?.max_upload_mb || MAX_UPLOAD_MB

  const clearTimer = () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
  }

  useEffect(() => {
    api.voiceStatus().then(setVoiceStatus).catch(() => {})
    return () => {
      clearTimer()
      try {
        if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
          mediaRecorderRef.current.stop()
        }
      } catch {
        // noop
      }
      releaseMediaStream(streamRef.current)
      streamRef.current = null
      recordingLockRef.current = false
    }
  }, [])

  const runPreview = async (
    textOverride?: string,
    modeOverride?: 'text' | 'voice',
    spokenOverride?: string | null,
    transOverride?: string | null
  ): Promise<GrievancePreview | null> => {
    const text = (textOverride ?? description).trim()
    if (text.length < 3) {
      setPreview(null)
      setAnalysisStale(false)
      return null
    }
    setPreviewLoading(true)
    try {
      const p = await api.previewGrievance({
        original_text: text,
        locality: locality.trim() || 'Hyderabad',
        input_mode: modeOverride ?? inputMode,
        spoken_language: spokenOverride !== undefined ? spokenOverride : spokenLanguage,
        transcription_language:
          transOverride !== undefined ? transOverride : transcriptionLanguage,
        duration_hours: durationHours ? Number(durationHours) : null,
      })
      setPreview(p)
      setAnalysisStale(false)
      return p
    } catch (err) {
      setError(`Could not analyze text: ${(err as Error).message}`)
      return null
    } finally {
      setPreviewLoading(false)
    }
  }

  const processCompleteAudioBlob = async (
    blob: Blob,
    filename: string,
    wasInterrupted = false
  ) => {
    const langOption =
      VOICE_LANGUAGES.find((l) => l.code === selectedVoiceLang) || VOICE_LANGUAGES[0]
    if (!blob || blob.size < MIN_AUDIO_BYTES) {
      setVoicePhase('error')
      setVoiceNotice({
        type: 'warn',
        text: 'Recording is empty or too short. Please record your complaint again or type it below.',
      })
      return
    }
    if (blob.size > MAX_UPLOAD_BYTES) {
      setVoicePhase('error')
      setVoiceNotice({
        type: 'err',
        text: `Audio file (${(blob.size / (1024 * 1024)).toFixed(1)} MB) exceeds the ${maxUploadMb} MB limit. Please record a shorter complaint.`,
      })
      return
    }

    const reqId = ++voiceRequestIdRef.current
    setVoicePhase('transcribing_and_analyzing')
    setVoiceNotice({
      type: 'info',
      text: `${
        wasInterrupted ? 'Microphone disconnected — processing captured audio. ' : ''
      }Transcribing your recording in ${langOption.name} (${langOption.native_name})...`,
    })
    setVoiceResult(null)
    setLastProcessingMs(null)
    setDescription('')
    setPreview(null)
    setSpokenLanguage(null)
    setTranscriptionLanguage(null)
    setAnalysisStale(false)

    try {
      const batch = await api.analyzeAudioBatch(
        blob,
        filename,
        selectedVoiceLang,
        locality.trim() || 'Hyderabad',
        durationHours ? Number(durationHours) : null
      )
      if (reqId !== voiceRequestIdRef.current) return

      setVoiceResult(batch.transcription)
      setLastProcessingMs(batch.processing_ms)

      if (batch.is_abstained || batch.status !== 'OK' || !batch.analysis) {
        setVoicePhase('error')
        setPreview(null)
        setDescription('')
        setSpokenLanguage(null)
        setTranscriptionLanguage(null)
        setVoiceNotice({
          type: 'warn',
          text:
            batch.abstention_reason ||
            'Could not transcribe the recording clearly. Please re-record or type your complaint.',
        })
        return
      }

      setDescription(batch.analysis.original_text)
      setInputMode('voice')
      setSpokenLanguage(batch.analysis.spoken_language || selectedVoiceLang)
      setTranscriptionLanguage(batch.analysis.transcription_language || selectedVoiceLang)
      setPreview(batch.analysis)
      setAnalysisStale(false)
      setVoicePhase('ready')

      if (batch.analysis.language_warning) {
        setVoiceNotice({ type: 'warn', text: batch.analysis.language_warning })
      } else {
        setVoiceNotice({
          type: 'info',
          text: `${langOption.name} transcript ready (${(batch.processing_ms / 1000).toFixed(1)}s). Please review and edit if needed before submitting.`,
        })
      }
    } catch (err) {
      if (reqId !== voiceRequestIdRef.current) return
      setVoicePhase('error')
      setVoiceNotice({
        type: 'err',
        text: `Transcription failed: ${(err as Error).message}. Please try again or type your complaint.`,
      })
    }
  }

  const startRecording = async () => {
    // Hard concurrency guard against double-clicking / multiple simultaneous recordings
    if (recordingLockRef.current || voicePhase === 'recording' || voicePhase === 'transcribing_and_analyzing') {
      return
    }
    if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setVoicePhase('error')
      setVoiceNotice({
        type: 'err',
        text: 'Audio recording (MediaRecorder) is unavailable in this browser. Please upload an audio file or type your complaint.',
      })
      return
    }

    recordingLockRef.current = true
    interruptedRef.current = false
    voiceRequestIdRef.current += 1 // invalidate any in-flight previous upload
    setVoiceNotice(null)
    setError(null)
    setVoiceResult(null)
    // Clear stale previous voice transcript/analysis so old text never mixes with new recording
    setDescription('')
    setPreview(null)
    setSpokenLanguage(null)
    setTranscriptionLanguage(null)
    setAnalysisStale(false)

    try {
      let stream: MediaStream
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            channelCount: 1,
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        })
      } catch {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      }
      streamRef.current = stream
      chunksRef.current = []

      const track = stream.getAudioTracks()[0]
      const trackSettings = track?.getSettings ? track.getSettings() : {}
      const trackLabel = track?.label || 'default microphone'
      console.info('[Grievance360 Audio] Track initialized:', {
        label: trackLabel,
        sampleRate: trackSettings.sampleRate,
        channelCount: trackSettings.channelCount,
        echoCancellation: trackSettings.echoCancellation,
        noiseSuppression: trackSettings.noiseSuppression,
        autoGainControl: trackSettings.autoGainControl,
      })

      const mimeType = selectSupportedAudioMimeType()
      let recorder: MediaRecorder
      try {
        recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream)
      } catch {
        // Fallback if browser advertised MIME type fails instantiation
        recorder = new MediaRecorder(stream)
      }
      console.info('[Grievance360 Audio] MediaRecorder started (no timeslice):', {
        requestedMime: mimeType || 'browser-default',
        activeMime: recorder.mimeType,
      })

      recorder.ondataavailable = (ev) => {
        // Collect complete audio internally ONLY — zero live transcription
        if (ev.data && ev.data.size > 0) {
          chunksRef.current.push(ev.data)
        }
      }

      recorder.onerror = () => {
        interruptedRef.current = true
        setVoiceNotice({
          type: 'warn',
          text: 'Recording encountered a device error; finalizing captured audio...',
        })
        if (recorder.state !== 'inactive') {
          try {
            recorder.stop()
          } catch {
            // noop
          }
        }
      }

      recorder.onstop = async () => {
        clearTimer()
        const resolvedMime = recorder.mimeType || mimeType || 'audio/webm'
        const ext = extensionForMimeType(resolvedMime)
        const capturedChunks = chunksRef.current.slice()
        chunksRef.current = []
        releaseMediaStream(streamRef.current)
        streamRef.current = null
        mediaRecorderRef.current = null
        recordingLockRef.current = false
        setRecordingSeconds(0)
        setVoicePhase('finalizing')

        const combinedBlob = new Blob(capturedChunks, { type: resolvedMime })
        // Non-sensitive capture telemetry (no transcript or audio bytes logged)
        console.info('[Grievance360 Audio] Recording finalized:', {
          mimeType: combinedBlob.type,
          sizeBytes: combinedBlob.size,
          chunkCount: capturedChunks.length,
          interrupted: interruptedRef.current,
        })
        await processCompleteAudioBlob(
          combinedBlob,
          `complaint_${Date.now()}.${ext}`,
          interruptedRef.current
        )
      }

      // Detect unexpected microphone disconnect without losing captured chunks
      stream.getTracks().forEach((track) => {
        track.onended = () => {
          if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
            interruptedRef.current = true
            try {
              mediaRecorderRef.current.stop()
            } catch {
              // noop
            }
          }
        }
      })

      mediaRecorderRef.current = recorder
      recorder.start() // No timeslice: emits ONE clean complete container blob on stop()
      setVoicePhase('recording')
      setRecordingSeconds(0)

      timerRef.current = window.setInterval(() => {
        setRecordingSeconds((prev) => {
          const next = prev + 1
          if (next >= maxRecSeconds) {
            setVoiceNotice({
              type: 'info',
              text: `Reached maximum recording length (${formatElapsed(maxRecSeconds)}). Finalizing complete recording...`,
            })
            stopRecording()
          }
          return next
        })
      }, 1000)
    } catch (err) {
      clearTimer()
      releaseMediaStream(streamRef.current)
      streamRef.current = null
      recordingLockRef.current = false
      setVoicePhase('error')
      const name = (err as { name?: string })?.name || ''
      setVoiceNotice({
        type: 'err',
        text:
          name === 'NotAllowedError' || name === 'PermissionDeniedError'
            ? 'Microphone permission was denied. Allow microphone access in your browser settings, upload an audio file, or type your complaint.'
            : 'Unable to access microphone device. Check your microphone connection, upload an audio file, or type your complaint.',
      })
    }
  }

  const stopRecording = () => {
    const rec = mediaRecorderRef.current
    if (rec && rec.state === 'recording') {
      setVoicePhase('finalizing')
      try {
        rec.stop()
      } catch {
        releaseMediaStream(streamRef.current)
        streamRef.current = null
        recordingLockRef.current = false
        setVoicePhase('error')
      }
    }
  }

  const handleAudioFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (recordingLockRef.current || voicePhase === 'transcribing_and_analyzing') return
    await processCompleteAudioBlob(file, file.name, false)
  }

  const handleTranscriptChange = (val: string) => {
    setDescription(val)
    if (preview) {
      setAnalysisStale(true)
    }
  }

  const loadSampleDemo = async (sample: 'te' | 'ta' | 'hi' | 'en') => {
    const map = {
      te: {
        name: 'Srinivas Rao',
        text: 'మా రైల్వే స్టేషన్‌లో ఎక్స్‌ప్రెస్ రైళ్లు ఆగడం లేదు, ప్రయాణికులు తీవ్ర ఇబ్బంది పడుతున్నారు.',
        locality: 'Secunderabad',
        ward: 'Ward 149',
        hours: '72',
      },
      ta: {
        name: 'Karthik Subramanian',
        text: 'எங்கள் பகுதியில் சாலையில் பெரிய குழிகள் உள்ளன, உடனடியாக சீரமைக்க வேண்டும்.',
        locality: 'Ameerpet',
        ward: 'Ward 99',
        hours: '96',
      },
      hi: {
        name: 'Sunita Verma',
        text: 'हमारे इलाके में तीन दिन से कचरा नहीं उठाया गया है और बहुत बदबू आ रही है।',
        locality: 'Secunderabad',
        ward: 'Ward 149',
        hours: '72',
      },
      en: {
        name: 'David Joseph',
        text: 'There has been no drinking water supply in our locality for three days.',
        locality: 'Kukatpally',
        ward: 'Ward 114',
        hours: '72',
      },
    }[sample]

    setCitizenName(map.name)
    setCategory('')
    setLocality(map.locality)
    setWard(map.ward)
    setDurationHours(map.hours)
    setDescription(map.text)
    setInputMode('text')
    setSpokenLanguage(null)
    setTranscriptionLanguage(null)
    setVoiceResult(null)
    setVoiceNotice(null)
    setVoicePhase('idle')
    setError(null)
    await runPreview(map.text, 'text', null, null)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    // Prevent double-click duplicate submissions
    if (submitLockRef.current || submitting || voicePhase === 'recording' || voicePhase === 'transcribing_and_analyzing') {
      return
    }
    setError(null)
    if (citizenName.trim().length < 2) {
      setError('Please enter your full name (minimum 2 characters).')
      return
    }
    if (description.trim().length < 8) {
      setError('Please provide a complaint description (minimum 8 characters).')
      return
    }
    if (locality.trim().length < 2) {
      setError('Please enter your locality or area.')
      return
    }

    submitLockRef.current = true
    setSubmitting(true)
    try {
      // If citizen edited the transcript after batch processing, rerun classification/routing first!
      if (analysisStale || !preview) {
        await runPreview(
          description.trim(),
          inputMode,
          spokenLanguage,
          transcriptionLanguage
        )
      }

      const created = await api.submitGrievance({
        citizen_name: citizenName.trim(),
        citizen_contact: citizenContact.trim(),
        original_text: description.trim(),
        citizen_selected_category: category,
        selected_language: inputMode === 'voice' ? selectedVoiceLang : 'auto',
        input_mode: inputMode,
        spoken_language: inputMode === 'voice' ? spokenLanguage : null,
        transcription_language: inputMode === 'voice' ? transcriptionLanguage : null,
        locality: locality.trim(),
        ward: ward.trim(),
        address_landmark: landmark.trim(),
        duration_hours: durationHours ? Number(durationHours) : null,
      })
      setReceipt(created)
      setTrackQuery(created.tracking_id)
      setAnalysisStale(false)
      onSubmitted(created)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setSubmitting(false)
      submitLockRef.current = false
    }
  }

  const handleTrack = async (e: React.FormEvent) => {
    e.preventDefault()
    setTrackError(null)
    setFbMessage(null)
    if (!trackQuery.trim()) return
    try {
      const found = await api.trackGrievance(trackQuery.trim())
      setTrackResult(found)
    } catch (err) {
      setTrackResult(null)
      setTrackError((err as Error).message)
    }
  }

  const handleFeedback = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!trackResult) return
    setFbMessage(null)
    try {
      const updated = await api.submitFeedback(trackResult.id, {
        rating: fbRating,
        is_satisfied: fbSatisfied,
        comment: fbComment.trim() || undefined,
        action_requested: fbAction,
      })
      setTrackResult(updated)
      setFbComment('')
      setFbMessage(`Feedback recorded. Updated status: ${updated.status}.`)
    } catch (err) {
      setTrackError((err as Error).message)
    }
  }

  const isBusy =
    voicePhase === 'finalizing' || voicePhase === 'transcribing_and_analyzing'

  return (
    <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
      {/* Submission Form */}
      <div className="xl:col-span-3 space-y-5">
        <div className="civic-card p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3 mb-5 pb-4 border-b border-[#E3DDD0]">
            <div>
              <h3 className="text-base font-bold text-[#142B4A]">
                File a Civic Grievance
              </h3>
              <p className="text-xs text-slate-600 mt-0.5">
                Record your complete voice complaint or type directly —{' '}
                <strong>no language selection required</strong>.
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => loadSampleDemo('te')}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-semibold bg-[#EAF1F8] text-[#1D416B] border border-[#BBD0E6] hover:bg-[#DCE9F5]"
              >
                <Sparkles className="w-3 h-3 text-[#3976B9]" /> Telugu Railway
              </button>
              <button
                type="button"
                onClick={() => loadSampleDemo('ta')}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-semibold bg-[#EAF1F8] text-[#1D416B] border border-[#BBD0E6] hover:bg-[#DCE9F5]"
              >
                Tamil Road
              </button>
              <button
                type="button"
                onClick={() => loadSampleDemo('hi')}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-semibold bg-[#EAF1F8] text-[#1D416B] border border-[#BBD0E6] hover:bg-[#DCE9F5]"
              >
                Hindi Sanitation
              </button>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-[#142B4A] mb-1">
                  Citizen Name *
                </label>
                <input
                  type="text"
                  required
                  value={citizenName}
                  onChange={(e) => setCitizenName(e.target.value)}
                  placeholder="Enter your full name"
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm focus:border-[#3976B9]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#142B4A] mb-1">
                  Phone / Email (Optional)
                </label>
                <input
                  type="text"
                  value={citizenContact}
                  onChange={(e) => setCitizenContact(e.target.value)}
                  placeholder="For status notifications"
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm focus:border-[#3976B9]"
                />
              </div>
            </div>

            {/* Clean 3-Language Voice Recording Panel */}
            <div className="p-4 rounded-xl bg-[#EAF1F8] border border-[#C3D5E8] space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-bold text-[#142B4A]">
                    Voice Complaint Recording
                  </div>
                  <div className="text-[11px] text-[#1D416B]/90 mt-0.5">
                    {voiceStatus?.installed
                      ? `Select your language, record your complaint, review the transcript, and submit · Max ${formatElapsed(maxRecSeconds)} / ${maxUploadMb} MB`
                      : voiceStatus
                        ? `faster-whisper not installed — run: ${voiceStatus.install_instructions}`
                        : 'Checking speech-to-text engine...'}
                  </div>
                </div>
              </div>

              {/* Step 1: 3-language selector */}
              <div className="space-y-2">
                <div className="inline-flex flex-wrap items-center gap-1.5 p-1 rounded-lg bg-white border border-[#B8CBE0]" role="group" aria-label="Select voice language">
                  <span className="pl-2 pr-1 text-sm" aria-hidden="true">🇮🇳</span>
                  {VOICE_LANGUAGES.map((lang) => {
                    const active = selectedVoiceLang === lang.code
                    return (
                      <button
                        key={lang.code}
                        type="button"
                        disabled={isBusy || voicePhase === 'recording'}
                        onClick={() => setSelectedVoiceLang(lang.code)}
                        className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-colors disabled:opacity-60 ${
                          active
                            ? 'bg-[#142B4A] text-white shadow-sm'
                            : 'text-[#1D416B] hover:bg-[#EAF1F8]'
                        }`}
                      >
                        {lang.name}
                      </button>
                    )
                  })}
                </div>

                {/* Clear selected language indicator directly above the recording buttons */}
                <div className="text-xs font-semibold text-[#142B4A]">
                  Selected language:{' '}
                  <span className="text-[#3976B9]">
                    {VOICE_LANGUAGES.find((l) => l.code === selectedVoiceLang)?.name} ({VOICE_LANGUAGES.find((l) => l.code === selectedVoiceLang)?.native_name})
                  </span>
                </div>
              </div>

              {/* Step 2–4: Record / Stop / Upload */}
              <div className="flex flex-wrap items-center gap-2">
                {voicePhase === 'recording' ? (
                  <button
                    type="button"
                    onClick={stopRecording}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-red-600 text-white hover:bg-red-700"
                  >
                    <Square className="w-3.5 h-3.5 fill-current" /> Stop Recording ({formatElapsed(recordingSeconds)})
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={startRecording}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-[#142B4A] text-white hover:bg-[#1D416B] disabled:opacity-60"
                  >
                    <Mic className="w-3.5 h-3.5" /> Start Recording
                  </button>
                )}

                <button
                  type="button"
                  disabled={isBusy || voicePhase === 'recording'}
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-white text-[#1D416B] border border-[#B8CBE0] hover:bg-[#F5F9FD] disabled:opacity-60"
                  title="Upload a recorded audio file"
                >
                  <Upload className="w-3.5 h-3.5" /> Upload Audio
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="audio/*"
                  onChange={handleAudioFileUpload}
                  className="hidden"
                />
              </div>

              {/* Explicit Recording / Processing Stage Bar */}
              {voicePhase === 'recording' && (
                <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 flex items-center justify-between text-xs text-red-900">
                  <div className="flex items-center gap-2 font-semibold">
                    <span className="w-2.5 h-2.5 rounded-full bg-red-600 animate-pulse" />
                    Recording in {VOICE_LANGUAGES.find((l) => l.code === selectedVoiceLang)?.name}... Speak clearly, then click Stop Recording.
                  </div>
                  <span className="font-mono font-bold">
                    {formatElapsed(recordingSeconds)} / {formatElapsed(maxRecSeconds)}
                  </span>
                </div>
              )}

              {isBusy && (
                <div className="p-2.5 rounded-lg bg-white border border-[#B8CBE0] flex items-center gap-2 text-xs font-semibold text-[#1D416B]">
                  <RefreshCw className="w-3.5 h-3.5 animate-spin text-[#3976B9]" />
                  {voicePhase === 'finalizing'
                    ? 'Finalizing audio recording...'
                    : `Transcribing recording in ${VOICE_LANGUAGES.find((l) => l.code === selectedVoiceLang)?.name}...`}
                </div>
              )}

              {voiceNotice && voicePhase !== 'recording' && (
                <div
                  className={`p-2.5 rounded-lg text-xs border ${
                    voiceNotice.type === 'err'
                      ? 'bg-red-50 text-red-900 border-red-200'
                      : voiceNotice.type === 'warn'
                        ? 'bg-amber-50 text-amber-950 border-amber-300'
                        : 'bg-white text-[#142B4A] border-[#C3D5E8]'
                  }`}
                >
                  {voiceNotice.text}
                </div>
              )}
            </div>


            {/* Editable Complete Transcript / Typed Complaint */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-xs font-semibold text-[#142B4A]">
                  Complaint Text / Complete Editable Transcript *
                </label>
                <div className="flex items-center gap-2">
                  {inputMode === 'voice' && (
                    <button
                      type="button"
                      onClick={() => {
                        setInputMode('text')
                        setSpokenLanguage(null)
                        setTranscriptionLanguage(null)
                        setAnalysisStale(true)
                      }}
                      className="text-[11px] text-[#3976B9] underline hover:text-[#142B4A]"
                    >
                      Mark as typed
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={previewLoading || description.trim().length < 3 || voicePhase === 'recording'}
                    onClick={() => runPreview()}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-semibold bg-[#FAF7EF] text-[#1D416B] border border-[#CFC8B9] hover:bg-[#EAF1F8] disabled:opacity-50"
                  >
                    <Eye className="w-3 h-3" />
                    {previewLoading
                      ? 'Analyzing...'
                      : analysisStale
                        ? 'Re-run Analysis'
                        : 'Analyze Text'}
                  </button>
                </div>
              </div>
              <textarea
                rows={4}
                required
                disabled={voicePhase === 'recording'}
                value={description}
                onChange={(e) => handleTranscriptChange(e.target.value)}
                placeholder={
                  voicePhase === 'recording'
                    ? 'Recording audio... complete transcript will appear after you stop and processing finishes.'
                    : 'Record your complaint above or type in any of the 13 supported languages...'
                }
                className="w-full px-3 py-2.5 rounded-lg border border-[#CFC8B9] bg-white text-sm focus:border-[#3976B9] disabled:bg-stone-100"
              />
              {analysisStale && (
                <p className="text-[11px] font-semibold text-amber-800 mt-1">
                  Transcript modified — click <strong>Re-run Analysis</strong> (or submit to automatically refresh classification & routing).
                </p>
              )}
              <p className="text-[11px] text-slate-500 mt-1">
                Original complaint text is preserved verbatim and never silently translated.
              </p>
            </div>

            {/* ONE Consolidated Final AI Analysis Card */}
            {preview && (
              <div className={`p-4 rounded-xl bg-[#FAF7EF] border-2 space-y-3 ${analysisStale ? 'border-amber-400' : 'border-[#3976B9]/40'}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs font-bold uppercase tracking-wider text-[#1D416B]">
                    {analysisStale
                      ? 'Analysis Outdated — Re-run After Edit'
                      : 'Consolidated AI Analysis (Review Before Submission)'}
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[10.5px] px-2 py-0.5 rounded bg-white border border-[#D4CEC0] font-semibold text-[#142B4A]">
                      Mode: {inputMode === 'voice' ? 'Voice (Batch)' : 'Typed'}
                    </span>
                    <PriorityBadge level={preview.priority_level} score={preview.priority_score} />
                    {preview.needs_manual_review && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-bold bg-amber-100 text-amber-900 border border-amber-300">
                        <AlertTriangle className="w-3 h-3" /> Manual Review
                      </span>
                    )}
                    {preview.needs_manual_routing_review && !preview.needs_manual_review && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-bold bg-orange-100 text-orange-900 border border-orange-300">
                        Competing Authority
                      </span>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
                  <div className="p-2.5 rounded-lg bg-white border border-[#DDD7C9]">
                    <div className="text-[10.5px] text-slate-500">Detected Language</div>
                    <div className="font-bold text-[#142B4A]">
                      {formatLanguageLabel(preview.detected_language)}
                    </div>
                    <div className="text-[10px] text-slate-500">
                      {Math.round(preview.language_confidence * 100)}% certainty
                    </div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white border border-[#DDD7C9]">
                    <div className="text-[10.5px] text-slate-500">Predicted Category</div>
                    <div className="font-bold text-[#1D416B]">
                      {preview.predicted_category_label}
                    </div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white border border-[#DDD7C9]">
                    <div className="text-[10.5px] text-slate-500">Recommended Authority</div>
                    <div className="font-bold text-[#142B4A] leading-snug">
                      {preview.recommended_department_name}
                    </div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white border border-[#DDD7C9]">
                    <div className="text-[10.5px] text-slate-500">Classification Confidence</div>
                    <div className="font-bold text-[#142B4A]">
                      {Math.round(preview.classification_confidence * 100)}%
                    </div>
                    <div className="h-1.5 rounded-full bg-stone-200 mt-1 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          preview.needs_manual_review ? 'bg-amber-500' : 'bg-[#3976B9]'
                        }`}
                        style={{ width: `${Math.round(preview.classification_confidence * 100)}%` }}
                      />
                    </div>
                  </div>
                </div>

                {preview.language_warning && (
                  <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-300 text-[11px] text-amber-950">
                    {preview.language_warning}
                  </div>
                )}

                {preview.manual_review_reason && (
                  <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-300 text-[11px] text-amber-950">
                    <strong>Manual Review Status:</strong> {preview.manual_review_reason}
                  </div>
                )}

                {preview.manual_routing_reason && (
                  <div className="p-2.5 rounded-lg bg-orange-50 border border-orange-300 text-[11px] text-orange-950">
                    <strong>Authority Routing Notice:</strong> {preview.manual_routing_reason}
                  </div>
                )}

                <div className="text-[11px] text-slate-700">
                  <strong>Explanation:</strong> {preview.classification_explanation}
                </div>

                {voiceResult && !voiceResult.is_abstained && (
                  <div className="text-[10.5px] text-slate-500 pt-1 border-t border-[#E3DDD0] flex flex-wrap gap-x-4 gap-y-0.5">
                    <span>
                      Voice Language: <strong>{voiceResult.language_name || formatLanguageLabel(voiceResult.language)}</strong>
                    </span>
                    <span>Audio: {voiceResult.duration_seconds}s</span>
                    {lastProcessingMs !== null && <span>Processed: {(lastProcessingMs / 1000).toFixed(1)}s</span>}
                    <span>Engine: {voiceResult.engine}</span>
                  </div>
                )}
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-[#142B4A] mb-1">
                  Locality *
                </label>
                <input
                  list="locality-options"
                  required
                  value={locality}
                  onChange={(e) => setLocality(e.target.value)}
                  placeholder="e.g., Kukatpally"
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
                />
                <datalist id="locality-options">
                  {LOCALITY_SUGGESTIONS.map((loc) => (
                    <option key={loc} value={loc} />
                  ))}
                </datalist>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#142B4A] mb-1">
                  Category Hint (Optional)
                </label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value as GrievanceCategory | '')}
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
                >
                  <option value="">Auto-classify from full complaint</option>
                  {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
                    <option key={key} value={key}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-[#142B4A] mb-1">
                  Ward / Zone
                </label>
                <input
                  type="text"
                  value={ward}
                  onChange={(e) => setWard(e.target.value)}
                  placeholder="e.g., Ward 114"
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#142B4A] mb-1">
                  Duration (Hours)
                </label>
                <input
                  type="number"
                  min={1}
                  max={2400}
                  value={durationHours}
                  onChange={(e) => setDurationHours(e.target.value)}
                  placeholder="e.g., 72"
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#142B4A] mb-1">
                  Landmark / Street
                </label>
                <input
                  type="text"
                  value={landmark}
                  onChange={(e) => setLandmark(e.target.value)}
                  placeholder="Nearby junction"
                  className="w-full px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm"
                />
              </div>
            </div>

            {error && (
              <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800 font-medium">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting || isBusy || voicePhase === 'recording'}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-[#142B4A] text-white text-sm font-semibold hover:bg-[#1D416B] disabled:opacity-60 transition-colors"
            >
              <Send className="w-4 h-4" />
              {submitting ? 'Submitting Complaint...' : 'Confirm & Submit Grievance'}
            </button>
          </form>
        </div>

        {/* Submission Confirmation Receipt */}
        {receipt && (
          <div className="civic-card p-5 border-2 border-emerald-600/40 bg-emerald-50/40 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <CheckCircle2 className="w-6 h-6 text-emerald-700 shrink-0" />
                <div>
                  <h4 className="text-sm font-bold text-[#142B4A]">
                    Grievance Submitted Successfully
                  </h4>
                  <p className="text-xs text-slate-600">
                    Tracking ID:{' '}
                    <span className="font-mono font-bold text-[#142B4A]">
                      {receipt.tracking_id}
                    </span>
                  </p>
                </div>
              </div>
              <StatusBadge status={receipt.status} />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-white border border-emerald-200">
                <div className="text-slate-500">Detected Language</div>
                <div className="font-bold text-[#1D416B]">
                  {formatLanguageLabel(receipt.analysis?.detected_language)}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-white border border-emerald-200">
                <div className="text-slate-500">Input Mode</div>
                <div className="font-bold text-[#142B4A] capitalize">
                  {receipt.input_mode === 'voice' ? 'Voice (Batch)' : 'Typed'}
                </div>
                {receipt.input_mode === 'voice' && receipt.spoken_language && (
                  <div className="text-[10px] text-slate-600">
                    Spoken: {formatLanguageLabel(receipt.spoken_language)}
                  </div>
                )}
              </div>
              <div className="p-3 rounded-lg bg-white border border-emerald-200">
                <div className="text-slate-500">Predicted Category</div>
                <div className="font-bold text-[#142B4A]">
                  {receipt.needs_manual_review
                    ? 'Manual Review Required'
                    : CATEGORY_LABELS[receipt.analysis?.predicted_category || 'other']}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-white border border-emerald-200">
                <div className="text-slate-500">Recommended Authority</div>
                <div className="font-bold text-[#142B4A]">
                  {receipt.routing_decisions[0]?.recommended_department?.name || 'Pending'}
                </div>
              </div>
            </div>

            <div className="p-3 rounded-lg bg-white border border-emerald-200 text-xs">
              <div className="text-slate-500 font-semibold mb-0.5">
                Original Complaint Text (preserved verbatim)
              </div>
              <p className="text-[#142B4A] font-medium">{receipt.original_text}</p>
            </div>

            <PriorityVsConfidence
              priorityLevel={receipt.priority_level}
              priorityScore={receipt.priority_score}
              classificationConfidence={receipt.classification_confidence}
              compact
            />

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <MvpEngineTag />
              <div className="flex gap-2">
                <button
                  onClick={() => onNavigate('intelligence')}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#EAF1F8] text-[#1D416B] hover:bg-[#DCE9F5]"
                >
                  Inspect AI Analysis <ArrowRight className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => onNavigate('routing')}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#1D416B] text-white hover:bg-[#142B4A]"
                >
                  Admin Approval <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Track Status & Feedback Panel */}
      <div className="xl:col-span-2 space-y-5">
        <div className="civic-card p-5 space-y-4">
          <div>
            <h3 className="text-sm font-bold text-[#142B4A]">
              Track Complaint Status
            </h3>
            <p className="text-xs text-slate-600 mt-0.5">
              Enter your tracking ID (e.g., <code className="font-mono">GRV-2026-1001</code>)
            </p>
          </div>

          <form onSubmit={handleTrack} className="flex gap-2">
            <input
              type="text"
              value={trackQuery}
              onChange={(e) => setTrackQuery(e.target.value)}
              placeholder="GRV-2026-XXXX"
              className="flex-1 px-3 py-2 rounded-lg border border-[#CFC8B9] bg-white text-sm font-mono"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#3976B9] text-white text-xs font-semibold hover:bg-[#2E64A0]"
            >
              <Search className="w-3.5 h-3.5" /> Track
            </button>
          </form>

          {trackError && (
            <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800">
              {trackError}
            </div>
          )}

          {trackResult && (
            <div className="space-y-4 pt-2 border-t border-[#E5DFD2]">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-sm font-bold text-[#142B4A]">
                  {trackResult.tracking_id}
                </span>
                <div className="flex items-center gap-1.5">
                  <PriorityBadge level={trackResult.priority_level} />
                  <StatusBadge status={trackResult.status} />
                </div>
              </div>
              <p className="text-xs text-slate-700">{trackResult.original_text}</p>
              <div className="text-xs space-y-1 text-slate-600">
                <div>
                  <strong>Detected Language:</strong>{' '}
                  {formatLanguageLabel(trackResult.detected_language)}
                </div>
                <div>
                  <strong>Locality:</strong> {trackResult.locality}
                </div>
                <div>
                  <strong>Department:</strong>{' '}
                  {trackResult.assigned_department?.name || 'Pending administrator approval'}
                </div>
                <div>
                  <strong>Updates logged:</strong> {trackResult.audit_logs.length} audit events
                </div>
              </div>

              <form
                onSubmit={handleFeedback}
                className="p-3.5 rounded-lg bg-[#EAF1F8] border border-[#C7D9EB] space-y-3"
              >
                <div className="flex items-center gap-1.5 text-xs font-bold text-[#1D416B]">
                  <MessageSquare className="w-3.5 h-3.5" />
                  Resolution Feedback / Reopen / Escalate
                </div>
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div>
                    <label className="block font-medium mb-1">Rating (1–5)</label>
                    <select
                      value={fbRating}
                      onChange={(e) => setFbRating(Number(e.target.value))}
                      className="w-full px-2 py-1.5 rounded border border-[#B8CBE0] bg-white"
                    >
                      {[5, 4, 3, 2, 1].map((n) => (
                        <option key={n} value={n}>
                          {n} / 5
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block font-medium mb-1">Action</label>
                    <select
                      value={fbAction}
                      onChange={(e) =>
                        setFbAction(e.target.value as 'NONE' | 'REOPEN' | 'ESCALATE')
                      }
                      className="w-full px-2 py-1.5 rounded border border-[#B8CBE0] bg-white"
                    >
                      <option value="NONE">Feedback only</option>
                      <option value="REOPEN">Reopen issue</option>
                      <option value="ESCALATE">Escalate issue</option>
                    </select>
                  </div>
                </div>
                <label className="flex items-center gap-2 text-xs text-[#142B4A]">
                  <input
                    type="checkbox"
                    checked={fbSatisfied}
                    onChange={(e) => setFbSatisfied(e.target.checked)}
                  />
                  I am satisfied with the resolution
                </label>
                <textarea
                  rows={2}
                  value={fbComment}
                  onChange={(e) => setFbComment(e.target.value)}
                  placeholder="Share feedback or explain why the issue should be reopened..."
                  className="w-full px-2.5 py-1.5 rounded border border-[#B8CBE0] bg-white text-xs"
                />
                <button
                  type="submit"
                  className="px-3 py-1.5 rounded-lg bg-[#142B4A] text-white text-xs font-semibold hover:bg-[#1D416B]"
                >
                  Submit Feedback
                </button>
                {fbMessage && (
                  <p className="text-[11px] font-semibold text-emerald-800">{fbMessage}</p>
                )}
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
