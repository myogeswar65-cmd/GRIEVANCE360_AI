from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

GrievanceCategory = Literal[
    "water_supply",
    "roads",
    "electricity",
    "sanitation",
    "drainage",
    "public_health",
    "street_lighting",
    "railways",
    "public_transport",
    "traffic_safety",
    "government_services",
    "public_infrastructure",
    "environmental",
    "public_safety",
    "parks_public_spaces",
    "other",
]

LanguageCode = Literal[
    "en",
    "te",
    "hi",
    "ta",
    "kn",
    "ml",
    "mr",
    "bn",
    "gu",
    "pa",
    "ur",
    "or",
    "as",
    "auto",
]
InputMode = Literal["text", "voice"]
PriorityLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: Optional[str] = None
    primary_category: str
    sla_hours_default: int
    contact_email: Optional[str] = None


class PriorityRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    dimension: str
    max_weight: int
    description: str
    config_json: dict[str, Any]
    is_active: bool
    updated_at: datetime


class PriorityRuleUpdate(BaseModel):
    max_weight: int = Field(..., ge=5, le=80)
    is_active: Optional[bool] = None
    description: Optional[str] = None


class GrievanceCreate(BaseModel):
    citizen_name: str = Field(..., min_length=2, max_length=120)
    citizen_contact: Optional[str] = Field(default=None, max_length=80)
    original_text: str = Field(..., min_length=8, max_length=2000)
    citizen_selected_category: Optional[GrievanceCategory] = None
    selected_language: LanguageCode = "auto"
    input_mode: InputMode = "text"
    spoken_language: Optional[str] = Field(default=None, max_length=16)
    spoken_language_probability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    transcription_language: Optional[str] = Field(default=None, max_length=32)
    locality: str = Field(..., min_length=2, max_length=120)
    ward: Optional[str] = Field(default=None, max_length=64)
    address_landmark: Optional[str] = Field(default=None, max_length=240)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    duration_hours: Optional[int] = Field(default=None, ge=1, le=2400)


class SimilarComplaintOut(BaseModel):
    grievance_id: int
    tracking_id: str
    locality: str
    category: str
    status: str
    similarity_score: float
    distance_km: Optional[float] = None
    shared_concepts: list[str]
    excerpt: str
    note: str = "Related signal only — not automatically merged."


class ComplaintAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    grievance_id: int
    detected_language: str
    language_confidence: float
    language_explanation: str
    predicted_category: str
    classification_confidence: float
    english_understanding: str
    classification_explanation: str
    extracted_signals_json: dict[str, Any]
    category_scores_json: dict[str, Any]
    similar_complaints_json: list[dict[str, Any]]
    analysis_engine: str
    is_simulated_mvp: bool
    analyzed_at: datetime


class RoutingDecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    grievance_id: int
    recommended_department_id: int
    recommended_department: Optional[DepartmentOut] = None
    alternative_departments_json: list[dict[str, Any]]
    recommendation_reasons_json: list[str]
    priority_level: str
    priority_score: float
    priority_breakdown_json: dict[str, Any]
    classification_confidence: float
    decision_status: str
    final_department_id: Optional[int] = None
    final_department: Optional[DepartmentOut] = None
    override_reason: Optional[str] = None
    admin_notes: Optional[str] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class RoutingApprovalRequest(BaseModel):
    action: Literal["APPROVE", "OVERRIDE"]
    final_department_id: Optional[int] = None
    override_reason: Optional[str] = Field(default=None, max_length=500)
    admin_notes: Optional[str] = Field(default=None, max_length=500)
    reviewed_by: str = Field(..., min_length=2, max_length=120)


class ResolutionCreate(BaseModel):
    officer_name: str = Field(..., min_length=2, max_length=120)
    action_taken: str = Field(..., min_length=8, max_length=1500)
    evidence_summary: Optional[str] = Field(default=None, max_length=600)
    evidence_reference: Optional[str] = Field(default=None, max_length=500)
    resolution_status: Literal["IN_PROGRESS", "RESOLVED"] = "RESOLVED"


class ResolutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    grievance_id: int
    department_id: Optional[int] = None
    officer_name: str
    action_taken: str
    evidence_summary: Optional[str] = None
    evidence_reference: Optional[str] = None
    resolution_status: str
    resolved_at: datetime


class FeedbackCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    is_satisfied: bool
    comment: Optional[str] = Field(default=None, max_length=800)
    action_requested: Literal["NONE", "REOPEN", "ESCALATE"] = "NONE"


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    grievance_id: int
    rating: int
    is_satisfied: bool
    comment: Optional[str] = None
    action_requested: str
    submitted_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    grievance_id: int
    actor_role: str
    actor_name: str
    event_type: str
    previous_status: Optional[str] = None
    new_status: Optional[str] = None
    summary: str
    details_json: dict[str, Any]
    created_at: datetime


class WebhookDeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    grievance_id: int
    event_type: str
    target_url: Optional[str] = None
    signature_header: Optional[str] = None
    delivery_status: str
    http_status_code: Optional[int] = None
    response_excerpt: Optional[str] = None
    attempted_at: datetime


class GrievancePreviewRequest(BaseModel):
    original_text: str = Field(..., min_length=3, max_length=2000)
    locality: str = Field(default="Hyderabad", max_length=120)
    input_mode: InputMode = "text"
    spoken_language: Optional[str] = Field(default=None, max_length=16)
    spoken_language_probability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    transcription_language: Optional[str] = Field(default=None, max_length=32)
    duration_hours: Optional[int] = Field(default=None, ge=1, le=2400)


class GrievancePreviewOut(BaseModel):
    original_text: str
    detected_language: str
    detected_language_name: str
    language_confidence: float
    language_explanation: str
    spoken_language: Optional[str] = None
    spoken_language_name: Optional[str] = None
    transcription_language: Optional[str] = None
    text_detected_language: str
    text_detected_language_name: str
    language_consistent: Optional[bool] = None
    language_warning: Optional[str] = None
    predicted_category: str
    predicted_category_label: str
    classification_confidence: float
    needs_manual_review: bool
    manual_review_reason: Optional[str] = None
    needs_manual_routing_review: bool = False
    manual_routing_reason: Optional[str] = None
    classification_explanation: str
    recommended_department_name: str
    recommended_department_code: str
    priority_level: str
    priority_score: float
    matched_terms: list[str]
    analysis_engine: str


class GrievanceSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tracking_id: str
    citizen_name: str
    original_text: str
    english_summary: Optional[str] = None
    citizen_selected_category: Optional[str] = None
    selected_language: str
    input_mode: str
    locality: str
    ward: Optional[str] = None
    address_landmark: Optional[str] = None
    latitude: float
    longitude: float
    duration_hours: Optional[int] = None
    status: str
    assigned_department_id: Optional[int] = None
    assigned_department: Optional[DepartmentOut] = None
    priority_level: str
    priority_score: float
    sla_due_at: Optional[datetime] = None
    is_overdue: bool = False
    is_demo_seed: bool
    reopen_count: int
    created_at: datetime
    updated_at: datetime
    predicted_category: Optional[str] = None
    detected_language: Optional[str] = None
    spoken_language: Optional[str] = None
    transcription_language: Optional[str] = None
    needs_manual_review: bool = False
    manual_review_reason: Optional[str] = None
    needs_manual_routing_review: bool = False
    manual_routing_reason: Optional[str] = None
    preferred_language_differs: bool = False
    classification_confidence: Optional[float] = None
    latest_decision_status: Optional[str] = None
    recommended_department_name: Optional[str] = None
    has_citizen_email: bool = False
    forwarding_status: str = "NOT_APPROVED"
    acknowledgement_status: str = "NOT_FORWARDED"
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    department_reference: Optional[str] = None
    citizen_email_status: str = "NOT_SENT"
    citizen_email_sent_at: Optional[datetime] = None
    latest_webhook_status: Optional[str] = None


class GrievanceDetailOut(GrievanceSummaryOut):
    citizen_contact: Optional[str] = None
    citizen_email: Optional[str] = None
    analysis: Optional[ComplaintAnalysisOut] = None
    routing_decisions: list[RoutingDecisionOut] = []
    resolutions: list[ResolutionOut] = []
    feedback_entries: list[FeedbackOut] = []
    audit_logs: list[AuditLogOut] = []
    webhook_deliveries: list[WebhookDeliveryOut] = []


class GrievanceStatusUpdate(BaseModel):
    status: Literal["IN_PROGRESS", "ESCALATED", "CLOSED"]
    actor_name: str = Field(..., min_length=2, max_length=120)
    note: str = Field(..., min_length=4, max_length=500)


class DepartmentAcknowledgementRequest(BaseModel):
    acknowledged_by: str = Field(..., min_length=2, max_length=120)
    department_reference: Optional[str] = Field(default=None, max_length=120)
    note: Optional[str] = Field(default=None, max_length=500)
    source: Literal["ADMIN_MANUAL", "N8N_CALLBACK", "DEPARTMENT_EMAIL"] = "ADMIN_MANUAL"


class N8nAcknowledgeCallback(BaseModel):
    tracking_id: Optional[str] = Field(default=None, max_length=40)
    grievance_id: Optional[int] = None
    status: Literal["ACKNOWLEDGED", "FORWARDED", "FAILED"] = "ACKNOWLEDGED"
    acknowledged_by: str = Field(default="Department Workflow (n8n)", min_length=2, max_length=120)
    department_reference: Optional[str] = Field(default=None, max_length=120)
    note: Optional[str] = Field(default=None, max_length=500)
    email_sent: Optional[bool] = None
    email_recipient: Optional[str] = Field(default=None, max_length=160)


class CitizenNotifyRequest(BaseModel):
    recipient_email: Optional[str] = Field(default=None, max_length=160)
    actor_name: str = Field(default="Admin Dispatcher", min_length=2, max_length=120)
