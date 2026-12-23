-- GRIEVANCE360 AI — PostgreSQL Schema (Milestone 1)
-- Modular monolith relational schema supporting multilingual intake,
-- explainable AI analysis, human-in-the-loop smart routing, CivicPulse
-- geo-intelligence, resolution accountability, audit trail, and webhook delivery.

CREATE TABLE IF NOT EXISTS departments (
    id SERIAL PRIMARY KEY,
    code VARCHAR(40) UNIQUE NOT NULL,
    name VARCHAR(160) NOT NULL,
    description TEXT,
    primary_category VARCHAR(40) NOT NULL,
    sla_hours_default INTEGER NOT NULL DEFAULT 48,
    contact_email VARCHAR(160),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS priority_rules (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) UNIQUE NOT NULL,
    dimension VARCHAR(32) NOT NULL CHECK (dimension IN ('safety', 'duration', 'recurrence')),
    max_weight INTEGER NOT NULL,
    description TEXT NOT NULL,
    config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS grievances (
    id SERIAL PRIMARY KEY,
    tracking_id VARCHAR(32) UNIQUE NOT NULL,
    citizen_name VARCHAR(120) NOT NULL,
    citizen_contact VARCHAR(80),
    original_text TEXT NOT NULL,
    english_summary TEXT,
    citizen_selected_category VARCHAR(40),
    selected_language VARCHAR(16) NOT NULL DEFAULT 'en',
    input_mode VARCHAR(16) NOT NULL DEFAULT 'text' CHECK (input_mode IN ('text', 'voice')),
    locality VARCHAR(120) NOT NULL,
    ward VARCHAR(64),
    address_landmark VARCHAR(240),
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    duration_hours INTEGER,
    status VARCHAR(32) NOT NULL DEFAULT 'SUBMITTED' CHECK (
        status IN (
            'SUBMITTED',
            'ANALYZED',
            'PENDING_REVIEW',
            'ASSIGNED',
            'IN_PROGRESS',
            'RESOLVED',
            'REOPENED',
            'ESCALATED',
            'CLOSED'
        )
    ),
    assigned_department_id INTEGER REFERENCES departments(id),
    priority_level VARCHAR(16) DEFAULT 'MEDIUM' CHECK (priority_level IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW')),
    priority_score DOUBLE PRECISION DEFAULT 0,
    sla_due_at TIMESTAMPTZ,
    is_demo_seed BOOLEAN NOT NULL DEFAULT FALSE,
    reopen_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_grievances_tracking_id ON grievances(tracking_id);
CREATE INDEX IF NOT EXISTS idx_grievances_status ON grievances(status);
CREATE INDEX IF NOT EXISTS idx_grievances_locality ON grievances(locality);
CREATE INDEX IF NOT EXISTS idx_grievances_dept ON grievances(assigned_department_id);

CREATE TABLE IF NOT EXISTS complaint_analyses (
    id SERIAL PRIMARY KEY,
    grievance_id INTEGER UNIQUE NOT NULL REFERENCES grievances(id) ON DELETE CASCADE,
    detected_language VARCHAR(16) NOT NULL,
    language_confidence DOUBLE PRECISION NOT NULL,
    language_explanation TEXT NOT NULL,
    predicted_category VARCHAR(40) NOT NULL,
    classification_confidence DOUBLE PRECISION NOT NULL,
    english_understanding TEXT NOT NULL,
    classification_explanation TEXT NOT NULL,
    extracted_signals_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    category_scores_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    similar_complaints_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    analysis_engine VARCHAR(120) NOT NULL,
    is_simulated_mvp BOOLEAN NOT NULL DEFAULT TRUE,
    analyzed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS routing_decisions (
    id SERIAL PRIMARY KEY,
    grievance_id INTEGER NOT NULL REFERENCES grievances(id) ON DELETE CASCADE,
    recommended_department_id INTEGER NOT NULL REFERENCES departments(id),
    alternative_departments_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommendation_reasons_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    priority_level VARCHAR(16) NOT NULL,
    priority_score DOUBLE PRECISION NOT NULL,
    priority_breakdown_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    classification_confidence DOUBLE PRECISION NOT NULL,
    decision_status VARCHAR(24) NOT NULL DEFAULT 'PENDING_APPROVAL' CHECK (
        decision_status IN ('PENDING_APPROVAL', 'APPROVED', 'OVERRIDDEN')
    ),
    final_department_id INTEGER REFERENCES departments(id),
    override_reason TEXT,
    admin_notes TEXT,
    reviewed_by VARCHAR(120),
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_routing_grievance ON routing_decisions(grievance_id);
CREATE INDEX IF NOT EXISTS idx_routing_status ON routing_decisions(decision_status);

CREATE TABLE IF NOT EXISTS resolution_records (
    id SERIAL PRIMARY KEY,
    grievance_id INTEGER NOT NULL REFERENCES grievances(id) ON DELETE CASCADE,
    department_id INTEGER REFERENCES departments(id),
    officer_name VARCHAR(120) NOT NULL,
    action_taken TEXT NOT NULL,
    evidence_summary TEXT,
    evidence_reference VARCHAR(500),
    resolution_status VARCHAR(32) NOT NULL DEFAULT 'RESOLVED',
    resolved_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS citizen_feedback (
    id SERIAL PRIMARY KEY,
    grievance_id INTEGER NOT NULL REFERENCES grievances(id) ON DELETE CASCADE,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    is_satisfied BOOLEAN NOT NULL,
    comment TEXT,
    action_requested VARCHAR(32) NOT NULL DEFAULT 'NONE' CHECK (action_requested IN ('NONE', 'REOPEN', 'ESCALATE')),
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    grievance_id INTEGER NOT NULL REFERENCES grievances(id) ON DELETE CASCADE,
    actor_role VARCHAR(32) NOT NULL,
    actor_name VARCHAR(120) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    previous_status VARCHAR(32),
    new_status VARCHAR(32),
    summary TEXT NOT NULL,
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_grievance ON audit_logs(grievance_id);

CREATE TABLE IF NOT EXISTS webhook_deliveries (
    id SERIAL PRIMARY KEY,
    grievance_id INTEGER NOT NULL REFERENCES grievances(id) ON DELETE CASCADE,
    event_type VARCHAR(64) NOT NULL,
    target_url VARCHAR(500),
    payload_json JSONB NOT NULL,
    signature_header VARCHAR(128),
    delivery_status VARCHAR(32) NOT NULL CHECK (
        delivery_status IN ('DELIVERED', 'FAILED', 'SKIPPED_NOT_CONFIGURED')
    ),
    http_status_code INTEGER,
    response_excerpt TEXT,
    attempted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ai_test_cases (
    id SERIAL PRIMARY KEY,
    case_code VARCHAR(40) UNIQUE,
    text TEXT NOT NULL,
    expected_language VARCHAR(16) NOT NULL,
    expected_category VARCHAR(48) NOT NULL,
    expected_department_code VARCHAR(48) NOT NULL,
    input_mode VARCHAR(16) NOT NULL DEFAULT 'text' CHECK (input_mode IN ('text', 'voice')),
    notes TEXT,
    is_builtin_seed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ai_evaluation_runs (
    id SERIAL PRIMARY KEY,
    engine_name VARCHAR(160) NOT NULL,
    total_cases INTEGER NOT NULL DEFAULT 0,
    category_accuracy DOUBLE PRECISION NOT NULL DEFAULT 0,
    language_accuracy DOUBLE PRECISION NOT NULL DEFAULT 0,
    department_accuracy DOUBLE PRECISION NOT NULL DEFAULT 0,
    low_confidence_rate DOUBLE PRECISION NOT NULL DEFAULT 0,
    manual_review_rate DOUBLE PRECISION NOT NULL DEFAULT 0,
    voice_tested_count INTEGER NOT NULL DEFAULT 0,
    voice_success_rate DOUBLE PRECISION,
    avg_processing_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
    metrics_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    results_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS voice_evaluation_results (
    id SERIAL PRIMARY KEY,
    reference_language VARCHAR(16) NOT NULL,
    reference_transcript TEXT,
    reference_category VARCHAR(48),
    reference_department_code VARCHAR(48),
    condition_tag VARCHAR(64),
    audio_filename VARCHAR(240),
    audio_duration_seconds DOUBLE PRECISION,
    stt_status VARCHAR(40) NOT NULL,
    is_abstained BOOLEAN NOT NULL DEFAULT FALSE,
    detected_language VARCHAR(16),
    language_probability DOUBLE PRECISION,
    actual_transcript TEXT,
    wer DOUBLE PRECISION,
    cer DOUBLE PRECISION,
    native_script_match BOOLEAN,
    language_correct BOOLEAN,
    predicted_category VARCHAR(48),
    category_correct BOOLEAN,
    recommended_department_code VARCHAR(48),
    department_correct BOOLEAN,
    processing_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
    engine_name VARCHAR(120) NOT NULL,
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
