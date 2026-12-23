export type GrievanceCategory =
  | 'water_supply'
  | 'roads'
  | 'electricity'
  | 'sanitation'
  | 'drainage'
  | 'public_health'
  | 'street_lighting'
  | 'railways'
  | 'public_transport'
  | 'traffic_safety'
  | 'government_services'
  | 'public_infrastructure'
  | 'environmental'
  | 'public_safety'
  | 'parks_public_spaces'
  | 'other'

export type LanguageCode =
  | 'en'
  | 'te'
  | 'hi'
  | 'ta'
  | 'kn'
  | 'ml'
  | 'mr'
  | 'bn'
  | 'gu'
  | 'pa'
  | 'ur'
  | 'or'
  | 'as'
  | 'auto'
export type InputMode = 'text' | 'voice'
export type PriorityLevel = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW'

export const CATEGORY_LABELS: Record<string, string> = {
  water_supply: 'Water Supply',
  roads: 'Roads',
  electricity: 'Electricity',
  sanitation: 'Sanitation',
  drainage: 'Drainage',
  public_health: 'Public Health',
  street_lighting: 'Street Lighting',
  railways: 'Railways & Railway Services',
  public_transport: 'Public Transport',
  traffic_safety: 'Traffic & Road Safety',
  government_services: 'Government Service Issues',
  public_infrastructure: 'Public Infrastructure',
  environmental: 'Environmental Issues',
  public_safety: 'Public Safety',
  parks_public_spaces: 'Parks & Public Spaces',
  other: 'Other',
}

export interface LanguageOption {
  code: Exclude<LanguageCode, 'auto'>
  name: string
  native_name: string
  speech_locale: string
  voice_support: 'standard' | 'browser_dependent' | 'limited'
  voice_note: string
}

export const SUPPORTED_LANGUAGES: LanguageOption[] = [
  { code: 'en', name: 'English', native_name: 'English', speech_locale: 'en-IN', voice_support: 'standard', voice_note: 'Widely supported in Chrome/Edge via en-IN recognition hint.' },
  { code: 'te', name: 'Telugu', native_name: 'తెలుగు', speech_locale: 'te-IN', voice_support: 'browser_dependent', voice_note: 'Browser-dependent via te-IN hint (typically available in Chrome/Edge).' },
  { code: 'hi', name: 'Hindi', native_name: 'हिन्दी', speech_locale: 'hi-IN', voice_support: 'standard', voice_note: 'Widely supported in Chrome/Edge via hi-IN recognition hint.' },
  { code: 'ta', name: 'Tamil', native_name: 'தமிழ்', speech_locale: 'ta-IN', voice_support: 'browser_dependent', voice_note: 'Browser-dependent via ta-IN hint; availability varies by OS/browser.' },
  { code: 'kn', name: 'Kannada', native_name: 'ಕನ್ನಡ', speech_locale: 'kn-IN', voice_support: 'browser_dependent', voice_note: 'Browser-dependent via kn-IN hint; availability varies by OS/browser.' },
  { code: 'ml', name: 'Malayalam', native_name: 'മലയാളം', speech_locale: 'ml-IN', voice_support: 'browser_dependent', voice_note: 'Browser-dependent via ml-IN hint; availability varies by OS/browser.' },
  { code: 'mr', name: 'Marathi', native_name: 'मराठी', speech_locale: 'mr-IN', voice_support: 'browser_dependent', voice_note: 'Browser-dependent via mr-IN hint; shares Devanagari script with Hindi.' },
  { code: 'bn', name: 'Bengali', native_name: 'বাংলা', speech_locale: 'bn-IN', voice_support: 'browser_dependent', voice_note: 'Browser-dependent via bn-IN hint; shares script with Assamese.' },
  { code: 'gu', name: 'Gujarati', native_name: 'ગુજરાતી', speech_locale: 'gu-IN', voice_support: 'browser_dependent', voice_note: 'Browser-dependent via gu-IN hint; availability varies by OS/browser.' },
  { code: 'pa', name: 'Punjabi', native_name: 'ਪੰਜਾਬੀ', speech_locale: 'pa-IN', voice_support: 'limited', voice_note: 'Limited browser support; Gurmukhi recognition (pa-IN) may be unavailable on some devices.' },
  { code: 'ur', name: 'Urdu', native_name: 'اردو', speech_locale: 'ur-IN', voice_support: 'limited', voice_note: 'Limited browser support; ur-IN recognition availability varies widely.' },
  { code: 'or', name: 'Odia', native_name: 'ଓଡ଼ିଆ', speech_locale: 'or-IN', voice_support: 'limited', voice_note: 'Frequently unsupported in browser speech APIs; typed input recommended.' },
  { code: 'as', name: 'Assamese', native_name: 'অসমীয়া', speech_locale: 'as-IN', voice_support: 'limited', voice_note: 'Frequently unsupported in browser speech APIs; typed input recommended.' },
]

export const LANGUAGE_LABELS: Record<string, string> = {
  en: 'English',
  te: 'Telugu (తెలుగు)',
  hi: 'Hindi (हिन्दी)',
  ta: 'Tamil (தமிழ்)',
  kn: 'Kannada (ಕನ್ನಡ)',
  ml: 'Malayalam (മലയാളം)',
  mr: 'Marathi (मराठी)',
  bn: 'Bengali (বাংলা)',
  gu: 'Gujarati (ગુજરાતી)',
  pa: 'Punjabi (ਪੰਜਾਬੀ)',
  ur: 'Urdu (اردو)',
  or: 'Odia (ଓଡ଼ିଆ)',
  as: 'Assamese (অসমীয়া)',
  auto: 'Auto Detect',
}

export function formatLanguageLabel(code?: string | null): string {
  if (!code) return '—'
  const base = code.split('-')[0].toLowerCase()
  return LANGUAGE_LABELS[base] || code.toUpperCase()
}

export const CATEGORY_COLORS: Record<string, string> = {
  water_supply: '#3976B9',
  roads: '#B45309',
  electricity: '#CA8A04',
  sanitation: '#15803D',
  drainage: '#0F766E',
  public_health: '#B91C1C',
  street_lighting: '#6D28D9',
  railways: '#1E3A8A',
  public_transport: '#0284C7',
  traffic_safety: '#EA580C',
  government_services: '#4338CA',
  public_infrastructure: '#57534E',
  environmental: '#166534',
  public_safety: '#991B1B',
  parks_public_spaces: '#047857',
  other: '#475569',
}

export interface Department {
  id: number
  code: string
  name: string
  description?: string | null
  primary_category: string
  sla_hours_default: number
  contact_email?: string | null
}

export interface PriorityRule {
  id: number
  name: string
  dimension: 'safety' | 'duration' | 'recurrence'
  max_weight: number
  description: string
  config_json: Record<string, unknown>
  is_active: boolean
  updated_at: string
}

export interface SimilarComplaint {
  grievance_id: number
  tracking_id: string
  locality: string
  category: string
  status: string
  similarity_score: number
  distance_km?: number | null
  shared_concepts: string[]
  excerpt: string
  note: string
}

export interface ComplaintAnalysis {
  id: number
  grievance_id: number
  detected_language: string
  language_confidence: number
  language_explanation: string
  predicted_category: string
  classification_confidence: number
  english_understanding: string
  classification_explanation: string
  extracted_signals_json: {
    matched_terms?: string[]
    concepts?: string[]
    safety_flags?: string[]
    duration_hours?: number | null
    duration_reason?: string
    locality?: string
    similar_count?: number
    nearby_similar_count?: number
    preferred_language?: string
    preferred_language_differs?: boolean
    spoken_language?: string | null
    spoken_language_probability?: number | null
    text_detected_language?: string | null
    language_consistent?: boolean | null
    language_warning?: string | null
    transcription_language?: string | null
    transcription_language_differs?: boolean
    needs_manual_review?: boolean
    manual_review_reason?: string | null
  }
  category_scores_json: Record<string, number>
  similar_complaints_json: SimilarComplaint[]
  analysis_engine: string
  is_simulated_mvp: boolean
  analyzed_at: string
}

export interface AlternativeDepartment {
  department_id: number
  code: string
  name: string
  reason: string
}

export interface PriorityBreakdownDimension {
  score: number
  max_weight: number
  reason: string
  flags?: string[]
  duration_hours?: number | null
  similar_count?: number
  nearby_similar_count?: number
}

export interface RoutingDecision {
  id: number
  grievance_id: number
  recommended_department_id: number
  recommended_department?: Department | null
  alternative_departments_json: AlternativeDepartment[]
  recommendation_reasons_json: string[]
  priority_level: PriorityLevel
  priority_score: number
  priority_breakdown_json: {
    formula_note?: string
    total_possible_weight?: number
    safety?: PriorityBreakdownDimension
    duration?: PriorityBreakdownDimension
    recurrence?: PriorityBreakdownDimension
  }
  classification_confidence: number
  decision_status: 'PENDING_APPROVAL' | 'APPROVED' | 'OVERRIDDEN'
  final_department_id?: number | null
  final_department?: Department | null
  override_reason?: string | null
  admin_notes?: string | null
  reviewed_by?: string | null
  reviewed_at?: string | null
  created_at: string
}

export interface ResolutionRecord {
  id: number
  grievance_id: number
  department_id?: number | null
  officer_name: string
  action_taken: string
  evidence_summary?: string | null
  evidence_reference?: string | null
  resolution_status: string
  resolved_at: string
}

export interface CitizenFeedback {
  id: number
  grievance_id: number
  rating: number
  is_satisfied: boolean
  comment?: string | null
  action_requested: 'NONE' | 'REOPEN' | 'ESCALATE'
  submitted_at: string
}

export interface AuditLog {
  id: number
  grievance_id: number
  actor_role: string
  actor_name: string
  event_type: string
  previous_status?: string | null
  new_status?: string | null
  summary: string
  details_json: Record<string, unknown>
  created_at: string
}

export interface WebhookDelivery {
  id: number
  grievance_id: number
  event_type: string
  target_url?: string | null
  signature_header?: string | null
  delivery_status: 'DELIVERED' | 'FAILED' | 'SKIPPED_NOT_CONFIGURED'
  http_status_code?: number | null
  response_excerpt?: string | null
  attempted_at: string
}

export interface GrievanceSummary {
  id: number
  tracking_id: string
  citizen_name: string
  original_text: string
  english_summary?: string | null
  citizen_selected_category?: string | null
  selected_language: string
  input_mode: InputMode
  locality: string
  ward?: string | null
  address_landmark?: string | null
  latitude: number
  longitude: number
  duration_hours?: number | null
  status: string
  assigned_department_id?: number | null
  assigned_department?: Department | null
  priority_level: PriorityLevel
  priority_score: number
  sla_due_at?: string | null
  is_overdue: boolean
  is_demo_seed: boolean
  reopen_count: number
  created_at: string
  updated_at: string
  predicted_category?: string | null
  detected_language?: string | null
  spoken_language?: string | null
  transcription_language?: string | null
  needs_manual_review?: boolean
  manual_review_reason?: string | null
  needs_manual_routing_review?: boolean
  manual_routing_reason?: string | null
  preferred_language_differs?: boolean
  classification_confidence?: number | null
  latest_decision_status?: string | null
  recommended_department_name?: string | null
  has_citizen_email?: boolean
  forwarding_status?: string
  acknowledgement_status?: string
  acknowledged_at?: string | null
  acknowledged_by?: string | null
  department_reference?: string | null
  citizen_email_status?: string
  citizen_email_sent_at?: string | null
  latest_webhook_status?: string | null
}

export interface GrievanceDetail extends GrievanceSummary {
  citizen_contact?: string | null
  citizen_email?: string | null
  analysis?: ComplaintAnalysis | null
  routing_decisions: RoutingDecision[]
  resolutions: ResolutionRecord[]
  feedback_entries: CitizenFeedback[]
  audit_logs: AuditLog[]
  webhook_deliveries: WebhookDelivery[]
}

export interface CivicPulseOverview {
  disclaimer: string
  cluster_radius_km: number
  total_mapped_complaints: number
  hotspot_signal_count: number
  points: {
    id: number
    tracking_id: string
    locality: string
    ward?: string | null
    category: string
    category_label: string
    status: string
    priority_level: string
    priority_score: number
    latitude: number
    longitude: number
    language: string
    summary: string
    is_demo_seed: boolean
    created_at: string | null
  }[]
  clusters: {
    cluster_id: string
    category: string
    category_label: string
    complaint_count: number
    open_count: number
    localities: string[]
    center_lat: number
    center_lng: number
    radius_km: number
    signal_strength: string
    tracking_ids: string[]
    summary: string
    investigation_notice: string
  }[]
  category_breakdown: { category: string; label: string; count: number }[]
  locality_breakdown: {
    locality: string
    count: number
    dominant_category: string
    dominant_category_label: string
    dominant_count: number
  }[]
}

export interface GovernanceMetrics {
  kpis: {
    total_complaints: number
    pending_review: number
    in_progress: number
    resolved_complaints: number
    overdue_complaints: number
    reopened_complaints: number
    escalated_complaints: number
    avg_resolution_hours: number
    routing_acceptance_rate: number
    routing_override_rate: number
    total_reviewed_decisions: number
    repeated_unresolved_groups: number
    unassigned_complaints: number
    demo_seed_count: number
    live_submission_count: number
    forwarded_complaints?: number
    acknowledged_complaints?: number
    forwarding_failed_complaints?: number
    citizen_emails_sent?: number
  }
  department_distribution: {
    department_id: number
    code: string
    name: string
    total: number
    active: number
    resolved: number
    overdue: number
  }[]
  category_distribution: { category: string; label: string; count: number }[]
  language_distribution: { language: string; count: number }[]
  repeated_unresolved_issues: {
    locality: string
    category: string
    category_label: string
    active_count: number
  }[]
}

export interface IntegrationsStatus {
  database: { engine: string; approved_target: string }
  n8n_webhook: {
    configured: boolean
    signing_secret_configured: boolean
    callback_endpoint?: string
    status_note: string
    counts?: {
      forwarded: number
      acknowledged: number
      failed: number
    }
    recent_deliveries: {
      id: number
      grievance_id: number
      tracking_id?: string | null
      event_type: string
      delivery_status: string
      http_status_code?: number | null
      attempted_at: string | null
      response_excerpt?: string | null
    }[]
  }
  email_notifications?: {
    configured: boolean
    smtp_host?: string | null
    from_email?: string | null
    emails_sent_count: number
    status_note: string
  }
  power_bi_read_apis: {
    status: string
    note: string
    endpoints: string[]
    csv_endpoints?: string[]
  }
}

export type VoiceLanguageCode = 'te' | 'hi' | 'en'

export const VOICE_LANGUAGES: {
  code: VoiceLanguageCode
  name: string
  native_name: string
}[] = [
  { code: 'te', name: 'Telugu', native_name: 'తెలుగు' },
  { code: 'hi', name: 'Hindi', native_name: 'हिन्दी' },
  { code: 'en', name: 'English', native_name: 'English' },
]

export interface VoiceEngineStatus {
  engine: string
  installed: boolean
  model_size: string
  device: string
  compute_type: string
  model_loaded: boolean
  mode: string
  supported_languages: VoiceLanguageCode[]
  supported_language_names: Record<string, string>
  last_error?: string | null
  install_instructions?: string | null
  max_duration_seconds?: number
  max_upload_mb?: number
}

export interface VoiceAnalyzeResponse {
  status: 'OK' | 'UNCLEAR_AUDIO' | 'UNSUPPORTED_LANGUAGE' | 'AUDIO_TOO_LONG' | 'STT_ENGINE_UNAVAILABLE' | 'TRANSCRIPTION_ERROR'
  is_abstained: boolean
  abstention_reason?: string | null
  transcription: VoiceTranscriptionResult
  analysis: GrievancePreview | null
  processing_ms: number
}

export interface VoiceTranscriptionResult {
  status: 'OK' | 'UNCLEAR_AUDIO' | 'UNSUPPORTED_LANGUAGE' | 'AUDIO_TOO_LONG' | 'STT_ENGINE_UNAVAILABLE' | 'TRANSCRIPTION_ERROR'
  is_abstained: boolean
  abstention_reason?: string | null
  transcript: string
  language?: string | null
  language_name?: string | null
  spoken_language?: string | null
  spoken_language_name?: string | null
  transcription_language?: string | null
  duration_seconds: number
  avg_logprob?: number | null
  max_no_speech_prob?: number | null
  verified: boolean
  language_warning?: string | null
  engine: string
  processing_ms?: number
}

export interface GrievancePreview {
  original_text: string
  detected_language: string
  detected_language_name: string
  language_confidence: number
  language_explanation: string
  spoken_language?: string | null
  spoken_language_name?: string | null
  transcription_language?: string | null
  text_detected_language: string
  text_detected_language_name: string
  language_consistent?: boolean | null
  language_warning?: string | null
  forced_language_used?: boolean
  predicted_category: string
  predicted_category_label: string
  classification_confidence: number
  needs_manual_review: boolean
  manual_review_reason?: string | null
  needs_manual_routing_review?: boolean
  manual_routing_reason?: string | null
  classification_explanation: string
  recommended_department_name: string
  recommended_department_code: string
  priority_level: string
  priority_score: number
  matched_terms: string[]
  analysis_engine: string
}

export interface AITestCase {
  id: number
  case_code?: string | null
  text: string
  expected_language: string
  expected_category: string
  expected_department_code: string
  input_mode: InputMode
  notes?: string | null
  is_builtin_seed: boolean
  created_at?: string | null
}

export interface EvaluationResultRow {
  case_id?: number
  case_code?: string | null
  text: string
  input_mode: InputMode
  detected_language: string
  detected_language_name: string
  language_confidence: number
  text_detected_language: string
  language_explanation?: string
  predicted_category: string
  predicted_category_label: string
  recommended_department_code: string
  recommended_department_name: string
  classification_confidence: number
  priority_level: string
  priority_score: number
  reason: string
  needs_manual_review: boolean
  needs_manual_routing_review: boolean
  manual_routing_reason?: string | null
  is_low_confidence: boolean
  expected_language?: string | null
  expected_category?: string | null
  expected_department_code?: string | null
  language_correct?: boolean | null
  category_correct?: boolean | null
  department_correct?: boolean | null
  processing_ms: number
  transcription_status?: string | null
  engine_name?: string
  notes?: string | null
}

export interface EvaluationRun {
  id: number
  engine_name: string
  total_cases: number
  category_accuracy: number
  language_accuracy: number
  department_accuracy: number
  low_confidence_rate: number
  manual_review_rate: number
  voice_tested_count: number
  voice_success_rate: number | null
  avg_processing_ms: number
  metrics_json: {
    per_category_accuracy: { category: string; label: string; total: number; correct: number; accuracy: number }[]
    per_language_accuracy: { language: string; name: string; total: number; correct: number; accuracy: number }[]
    confusion_matrix: Record<string, Record<string, number>>
    low_confidence_threshold: number
    voice_note: string
  }
  results_json: EvaluationResultRow[]
  created_at: string | null
}

export interface HealthInfo {
  status: string
  service: string
  version: string
  database_mode: string
  ai_engine_mode: string
  n8n_webhook_configured: boolean
  email_notifications_configured?: boolean
}
