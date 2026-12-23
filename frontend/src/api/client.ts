import type {
  AITestCase,
  CivicPulseOverview,
  Department,
  EvaluationResultRow,
  EvaluationRun,
  GovernanceMetrics,
  GrievanceCategory,
  GrievanceDetail,
  GrievancePreview,
  GrievanceSummary,
  HealthInfo,
  InputMode,
  IntegrationsStatus,
  LanguageCode,
  PriorityRule,
  VoiceAnalyzeResponse,
  VoiceEngineStatus,
  VoiceLanguageCode,
  VoiceTranscriptionResult,
} from '../types/grievance'

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'
const ADMIN_TOKEN = import.meta.env.VITE_ADMIN_API_TOKEN || ''

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(ADMIN_TOKEN ? { 'X-Admin-Token': ADMIN_TOKEN } : {}),
      ...(options?.headers || {}),
    },
    ...options,
  })
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const err = await res.json()
      if (err?.detail) {
        message = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail)
      }
    } catch {
      // keep default message
    }
    throw new Error(message)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => request<HealthInfo>('/health'),
  voiceStatus: () => request<VoiceEngineStatus>('/voice/status'),
  transcribeAudio: async (
    blob: Blob,
    filename = 'recording.webm',
    language: VoiceLanguageCode = 'en'
  ): Promise<VoiceTranscriptionResult> => {
    const form = new FormData()
    form.append('file', blob, filename)
    form.append('language', language)
    const res = await fetch(`${API_BASE}/voice/transcribe`, {
      method: 'POST',
      body: form,
    })
    if (!res.ok) {
      let message = `Transcription failed (${res.status})`
      try {
        const err = await res.json()
        if (err?.detail) message = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail)
      } catch {
        // keep default message
      }
      throw new Error(message)
    }
    return res.json() as Promise<VoiceTranscriptionResult>
  },
  analyzeAudioBatch: async (
    blob: Blob,
    filename = 'recording.webm',
    language: VoiceLanguageCode = 'en',
    locality = 'Hyderabad',
    durationHours?: number | null
  ): Promise<VoiceAnalyzeResponse> => {
    const form = new FormData()
    form.append('file', blob, filename)
    form.append('language', language)
    form.append('locality', locality || 'Hyderabad')
    if (durationHours && durationHours > 0) {
      form.append('duration_hours', String(durationHours))
    }
    const res = await fetch(`${API_BASE}/voice/analyze`, {
      method: 'POST',
      body: form,
    })
    if (!res.ok) {
      let message = `Voice processing failed (${res.status})`
      try {
        const err = await res.json()
        if (err?.detail) message = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail)
      } catch {
        // keep default message
      }
      throw new Error(message)
    }
    return res.json() as Promise<VoiceAnalyzeResponse>
  },
  previewGrievance: (payload: {
    original_text: string
    locality?: string
    input_mode?: InputMode
    spoken_language?: string | null
    spoken_language_probability?: number | null
    transcription_language?: string | null
    duration_hours?: number | null
  }) =>
    request<GrievancePreview>('/grievances/preview', {
      method: 'POST',
      body: JSON.stringify({
        original_text: payload.original_text,
        locality: payload.locality || 'Hyderabad',
        input_mode: payload.input_mode || 'text',
        spoken_language: payload.spoken_language || undefined,
        spoken_language_probability: payload.spoken_language_probability ?? undefined,
        transcription_language: payload.transcription_language || undefined,
        duration_hours: payload.duration_hours || undefined,
      }),
    }),
  departments: () => request<Department[]>('/departments'),
  listGrievances: (params?: Record<string, string>) => {
    const qs = params ? new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString() : ''
    return request<GrievanceSummary[]>(`/grievances${qs ? `?${qs}` : ''}`)
  },
  getGrievance: (id: number) => request<GrievanceDetail>(`/grievances/${id}`),
  trackGrievance: (trackingId: string) =>
    request<GrievanceDetail>(`/grievances/track/${encodeURIComponent(trackingId.trim())}`),
  submitGrievance: (payload: {
    citizen_name: string
    citizen_contact?: string
    original_text: string
    citizen_selected_category?: GrievanceCategory | ''
    selected_language?: LanguageCode
    input_mode: InputMode
    spoken_language?: string | null
    spoken_language_probability?: number | null
    transcription_language?: string | null
    locality: string
    ward?: string
    address_landmark?: string
    duration_hours?: number | null
  }) => {
    const body = {
      ...payload,
      selected_language: payload.selected_language || 'auto',
      citizen_selected_category: payload.citizen_selected_category || undefined,
      citizen_contact: payload.citizen_contact || undefined,
      spoken_language:
        payload.input_mode === 'voice' && payload.spoken_language
          ? payload.spoken_language
          : undefined,
      spoken_language_probability:
        payload.input_mode === 'voice' && typeof payload.spoken_language_probability === 'number'
          ? payload.spoken_language_probability
          : undefined,
      transcription_language:
        payload.input_mode === 'voice' && payload.transcription_language
          ? payload.transcription_language
          : undefined,
      ward: payload.ward || undefined,
      address_landmark: payload.address_landmark || undefined,
      duration_hours: payload.duration_hours || undefined,
    }
    return request<GrievanceDetail>('/grievances', {
      method: 'POST',
      body: JSON.stringify(body),
    })
  },
  reanalyze: (grievanceId: number) =>
    request<GrievanceDetail>(`/intelligence/grievances/${grievanceId}/reanalyze`, {
      method: 'POST',
    }),
  priorityRules: () => request<PriorityRule[]>('/routing/rules'),
  updatePriorityRule: (ruleId: number, payload: { max_weight: number; is_active?: boolean }) =>
    request<PriorityRule>(`/routing/rules/${ruleId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  reviewRouting: (
    decisionId: number,
    payload: {
      action: 'APPROVE' | 'OVERRIDE'
      final_department_id?: number
      override_reason?: string
      admin_notes?: string
      reviewed_by: string
    }
  ) =>
    request<GrievanceDetail>(`/routing/decisions/${decisionId}/review`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitResolution: (
    grievanceId: number,
    payload: {
      officer_name: string
      action_taken: string
      evidence_summary?: string
      evidence_reference?: string
      resolution_status: 'IN_PROGRESS' | 'RESOLVED'
    }
  ) =>
    request<GrievanceDetail>(`/grievances/${grievanceId}/resolution`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitFeedback: (
    grievanceId: number,
    payload: {
      rating: number
      is_satisfied: boolean
      comment?: string
      action_requested: 'NONE' | 'REOPEN' | 'ESCALATE'
    }
  ) =>
    request<GrievanceDetail>(`/grievances/${grievanceId}/feedback`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateStatus: (
    grievanceId: number,
    payload: { status: 'IN_PROGRESS' | 'ESCALATED' | 'CLOSED'; actor_name: string; note: string }
  ) =>
    request<GrievanceDetail>(`/grievances/${grievanceId}/status`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  forwardGrievance: (grievanceId: number) =>
    request<GrievanceDetail>(`/grievances/${grievanceId}/forward`, {
      method: 'POST',
    }),
  acknowledgeGrievance: (
    grievanceId: number,
    payload: {
      acknowledged_by: string
      department_reference?: string
      note?: string
      source?: 'ADMIN_MANUAL' | 'N8N_CALLBACK' | 'DEPARTMENT_EMAIL'
    }
  ) =>
    request<GrievanceDetail>(`/grievances/${grievanceId}/acknowledge`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  notifyCitizen: (
    grievanceId: number,
    payload: { recipient_email?: string; actor_name?: string }
  ) =>
    request<GrievanceDetail>(`/grievances/${grievanceId}/notify-citizen`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  civicPulse: () => request<CivicPulseOverview>('/civic-pulse/overview'),
  governanceMetrics: () => request<GovernanceMetrics>('/governance/metrics'),
  integrationsStatus: () => request<IntegrationsStatus>('/integrations/status'),
  listTestCases: () => request<AITestCase[]>('/evaluation/cases'),
  createTestCase: (payload: {
    text: string
    expected_language: string
    expected_category: string
    expected_department_code: string
    input_mode?: InputMode
    notes?: string
  }) =>
    request<AITestCase>('/evaluation/cases', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteTestCase: (caseId: number) =>
    request<{ deleted: boolean; id: number }>(`/evaluation/cases/${caseId}`, {
      method: 'DELETE',
    }),
  evaluateSingle: (payload: {
    text: string
    expected_language?: string
    expected_category?: string
    expected_department_code?: string
    input_mode?: InputMode
    spoken_language?: string | null
    spoken_language_probability?: number | null
    transcription_status?: string | null
  }) =>
    request<EvaluationResultRow>('/evaluation/single', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  runEvaluation: () =>
    request<EvaluationRun>('/evaluation/run', { method: 'POST' }),
  latestEvaluationRun: () =>
    request<EvaluationRun | null>('/evaluation/runs/latest'),
  voiceEvalCapabilities: () =>
    request<{
      languages: {
        code: string
        name: string
        whisper_tokenizer_support: boolean
        expected_tier_on_small: string
        native_script_note: string
      }[]
      model_comparison: {
        model: string
        indian_language_support: string
        relative_accuracy: string
        ram_cpu_requirements: string
        speed_short_clip_cpu: string
        offline_capable: boolean
        disk_size: string
        deployment_complexity: string
        paid_api: boolean
        status: string
      }[]
    }>('/voice-eval/capabilities'),
  voiceEvalReport: () =>
    request<{
      total_real_voice_samples: number
      evaluated_languages_count: number
      total_supported_languages: number
      disclaimer: string
      per_language: {
        code: string
        name: string
        whisper_tokenizer_support: boolean
        expected_tier_on_small: string
        status: string
        sample_count: number
        lang_detection_accuracy: number | null
        avg_wer: number | null
        avg_cer: number | null
        native_script_rate: number | null
        unclear_audio_rate: number | null
        post_stt_category_accuracy: number | null
        avg_processing_ms: number | null
      }[]
      recent_results: {
        id: number
        reference_language: string
        reference_language_name: string
        reference_transcript: string | null
        condition_tag: string | null
        audio_filename: string | null
        audio_duration_seconds: number | null
        stt_status: string
        is_abstained: boolean
        detected_language: string | null
        detected_language_name: string | null
        language_probability: number | null
        actual_transcript: string | null
        wer: number | null
        cer: number | null
        native_script_match: boolean | null
        language_correct: boolean | null
        predicted_category: string | null
        predicted_category_label: string | null
        category_correct: boolean | null
        recommended_department_code: string | null
        department_correct: boolean | null
        processing_ms: number
        engine_name: string
        details_json: Record<string, unknown>
        created_at: string | null
      }[]
    }>('/voice-eval/report'),
  evaluateVoiceSample: async (formData: FormData) => {
    const res = await fetch(`${API_BASE}/voice-eval/evaluate`, {
      method: 'POST',
      body: formData,
    })
    if (!res.ok) {
      let msg = `Voice evaluation failed (${res.status})`
      try {
        const err = await res.json()
        if (err?.detail) msg = String(err.detail)
      } catch {
        // ignore
      }
      throw new Error(msg)
    }
    return res.json()
  },
  deleteVoiceEvalResult: (id: number) =>
    request<{ deleted: boolean; id: number }>(`/voice-eval/results/${id}`, {
      method: 'DELETE',
    }),
}
