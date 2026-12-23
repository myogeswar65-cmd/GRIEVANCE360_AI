from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    description = Column(Text, nullable=True)
    primary_category = Column(String(40), nullable=False)
    sla_hours_default = Column(Integer, nullable=False, default=48)
    contact_email = Column(String(160), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class PriorityRule(Base):
    __tablename__ = "priority_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    dimension = Column(String(32), nullable=False)  # safety | duration | recurrence
    max_weight = Column(Integer, nullable=False)
    description = Column(Text, nullable=False)
    config_json = Column(JSON, nullable=False, default=dict)
    is_active = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class Grievance(Base):
    __tablename__ = "grievances"

    id = Column(Integer, primary_key=True, index=True)
    tracking_id = Column(String(32), unique=True, nullable=False, index=True)
    citizen_name = Column(String(120), nullable=False)
    citizen_contact = Column(String(80), nullable=True)
    original_text = Column(Text, nullable=False)
    english_summary = Column(Text, nullable=True)
    citizen_selected_category = Column(String(40), nullable=True)
    selected_language = Column(String(16), nullable=False, default="en")
    input_mode = Column(String(16), nullable=False, default="text")  # text | voice
    locality = Column(String(120), nullable=False, index=True)
    ward = Column(String(64), nullable=True)
    address_landmark = Column(String(240), nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    duration_hours = Column(Integer, nullable=True)
    status = Column(String(32), nullable=False, default="SUBMITTED", index=True)
    assigned_department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)
    priority_level = Column(String(16), nullable=False, default="MEDIUM")
    priority_score = Column(Float, nullable=False, default=0.0)
    sla_due_at = Column(DateTime(timezone=True), nullable=True)
    is_demo_seed = Column(Boolean, nullable=False, default=False)
    reopen_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    assigned_department = relationship("Department", foreign_keys=[assigned_department_id])
    analysis = relationship(
        "ComplaintAnalysis",
        back_populates="grievance",
        uselist=False,
        cascade="all, delete-orphan",
    )
    routing_decisions = relationship(
        "RoutingDecision",
        back_populates="grievance",
        order_by="desc(RoutingDecision.created_at)",
        cascade="all, delete-orphan",
    )
    resolutions = relationship(
        "ResolutionRecord",
        back_populates="grievance",
        order_by="desc(ResolutionRecord.resolved_at)",
        cascade="all, delete-orphan",
    )
    feedback_entries = relationship(
        "CitizenFeedback",
        back_populates="grievance",
        order_by="desc(CitizenFeedback.submitted_at)",
        cascade="all, delete-orphan",
    )
    audit_logs = relationship(
        "AuditLog",
        back_populates="grievance",
        order_by="asc(AuditLog.created_at)",
        cascade="all, delete-orphan",
    )
    webhook_deliveries = relationship(
        "WebhookDelivery",
        back_populates="grievance",
        order_by="desc(WebhookDelivery.attempted_at)",
        cascade="all, delete-orphan",
    )


class ComplaintAnalysis(Base):
    __tablename__ = "complaint_analyses"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(
        Integer, ForeignKey("grievances.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    detected_language = Column(String(16), nullable=False)
    language_confidence = Column(Float, nullable=False)
    language_explanation = Column(Text, nullable=False)
    predicted_category = Column(String(40), nullable=False)
    classification_confidence = Column(Float, nullable=False)
    english_understanding = Column(Text, nullable=False)
    classification_explanation = Column(Text, nullable=False)
    extracted_signals_json = Column(JSON, nullable=False, default=dict)
    category_scores_json = Column(JSON, nullable=False, default=dict)
    similar_complaints_json = Column(JSON, nullable=False, default=list)
    analysis_engine = Column(String(120), nullable=False)
    is_simulated_mvp = Column(Boolean, nullable=False, default=True)
    analyzed_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    grievance = relationship("Grievance", back_populates="analysis")


class RoutingDecision(Base):
    __tablename__ = "routing_decisions"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(
        Integer, ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommended_department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    alternative_departments_json = Column(JSON, nullable=False, default=list)
    recommendation_reasons_json = Column(JSON, nullable=False, default=list)
    priority_level = Column(String(16), nullable=False)
    priority_score = Column(Float, nullable=False)
    priority_breakdown_json = Column(JSON, nullable=False, default=dict)
    classification_confidence = Column(Float, nullable=False)
    decision_status = Column(String(24), nullable=False, default="PENDING_APPROVAL", index=True)
    final_department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    override_reason = Column(Text, nullable=True)
    admin_notes = Column(Text, nullable=True)
    reviewed_by = Column(String(120), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    grievance = relationship("Grievance", back_populates="routing_decisions")
    recommended_department = relationship("Department", foreign_keys=[recommended_department_id])
    final_department = relationship("Department", foreign_keys=[final_department_id])


class ResolutionRecord(Base):
    __tablename__ = "resolution_records"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(
        Integer, ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    officer_name = Column(String(120), nullable=False)
    action_taken = Column(Text, nullable=False)
    evidence_summary = Column(Text, nullable=True)
    evidence_reference = Column(String(500), nullable=True)
    resolution_status = Column(String(32), nullable=False, default="RESOLVED")
    resolved_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    grievance = relationship("Grievance", back_populates="resolutions")
    department = relationship("Department", foreign_keys=[department_id])


class CitizenFeedback(Base):
    __tablename__ = "citizen_feedback"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(
        Integer, ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rating = Column(Integer, nullable=False)
    is_satisfied = Column(Boolean, nullable=False)
    comment = Column(Text, nullable=True)
    action_requested = Column(String(32), nullable=False, default="NONE")  # NONE | REOPEN | ESCALATE
    submitted_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    grievance = relationship("Grievance", back_populates="feedback_entries")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(
        Integer, ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_role = Column(String(32), nullable=False)  # CITIZEN | AI_ENGINE | ADMIN | OFFICER | SYSTEM
    actor_name = Column(String(120), nullable=False)
    event_type = Column(String(64), nullable=False)
    previous_status = Column(String(32), nullable=True)
    new_status = Column(String(32), nullable=True)
    summary = Column(Text, nullable=False)
    details_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    grievance = relationship("Grievance", back_populates="audit_logs")


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(
        Integer, ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type = Column(String(64), nullable=False)
    target_url = Column(String(500), nullable=True)
    payload_json = Column(JSON, nullable=False)
    signature_header = Column(String(128), nullable=True)
    delivery_status = Column(String(32), nullable=False)  # DELIVERED | FAILED | SKIPPED_NOT_CONFIGURED
    http_status_code = Column(Integer, nullable=True)
    response_excerpt = Column(Text, nullable=True)
    attempted_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    grievance = relationship("Grievance", back_populates="webhook_deliveries")


class AITestCase(Base):
    __tablename__ = "ai_test_cases"

    id = Column(Integer, primary_key=True, index=True)
    case_code = Column(String(40), unique=True, nullable=True, index=True)
    text = Column(Text, nullable=False)
    expected_language = Column(String(16), nullable=False)
    expected_category = Column(String(48), nullable=False)
    expected_department_code = Column(String(48), nullable=False)
    input_mode = Column(String(16), nullable=False, default="text")  # text | voice
    notes = Column(Text, nullable=True)
    is_builtin_seed = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class AIEvaluationRun(Base):
    __tablename__ = "ai_evaluation_runs"

    id = Column(Integer, primary_key=True, index=True)
    engine_name = Column(String(160), nullable=False)
    total_cases = Column(Integer, nullable=False, default=0)
    category_accuracy = Column(Float, nullable=False, default=0.0)
    language_accuracy = Column(Float, nullable=False, default=0.0)
    department_accuracy = Column(Float, nullable=False, default=0.0)
    low_confidence_rate = Column(Float, nullable=False, default=0.0)
    manual_review_rate = Column(Float, nullable=False, default=0.0)
    voice_tested_count = Column(Integer, nullable=False, default=0)
    voice_success_rate = Column(Float, nullable=True)
    avg_processing_ms = Column(Float, nullable=False, default=0.0)
    metrics_json = Column(JSON, nullable=False, default=dict)
    results_json = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class VoiceEvaluationResult(Base):
    """Stores ONLY real uploaded/recorded audio evaluations — never synthetic text scores."""

    __tablename__ = "voice_evaluation_results"

    id = Column(Integer, primary_key=True, index=True)
    reference_language = Column(String(16), nullable=False, index=True)  # Label only; NEVER forced into STT
    reference_transcript = Column(Text, nullable=True)
    reference_category = Column(String(48), nullable=True)
    reference_department_code = Column(String(48), nullable=True)
    condition_tag = Column(String(64), nullable=True)  # quiet | noise | pauses | code_mixed | accent
    audio_filename = Column(String(240), nullable=True)
    audio_duration_seconds = Column(Float, nullable=True)
    stt_status = Column(String(40), nullable=False)
    is_abstained = Column(Boolean, nullable=False, default=False)
    detected_language = Column(String(16), nullable=True)
    language_probability = Column(Float, nullable=True)
    actual_transcript = Column(Text, nullable=True)
    wer = Column(Float, nullable=True)
    cer = Column(Float, nullable=True)
    native_script_match = Column(Boolean, nullable=True)
    language_correct = Column(Boolean, nullable=True)
    predicted_category = Column(String(48), nullable=True)
    category_correct = Column(Boolean, nullable=True)
    recommended_department_code = Column(String(48), nullable=True)
    department_correct = Column(Boolean, nullable=True)
    processing_ms = Column(Float, nullable=False, default=0.0)
    engine_name = Column(String(120), nullable=False)
    details_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
