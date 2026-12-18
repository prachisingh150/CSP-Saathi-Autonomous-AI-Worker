-- ============================================================
-- CSP SAATHI
-- PostgreSQL Database Schema
-- ============================================================


-- ============================================================
-- 1. CUSTOMERS TABLE
-- ============================================================

CREATE TABLE IF NOT EXISTS customers (

    customer_id VARCHAR(20) PRIMARY KEY,

    customer_name VARCHAR(150) NOT NULL,

    preferred_language VARCHAR(30) NOT NULL,

    followup_consent VARCHAR(20) NOT NULL,

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT check_customer_language
    CHECK (
        preferred_language IN (
            'Hindi',
            'English'
        )
    ),

    CONSTRAINT check_customer_consent
    CHECK (
        followup_consent IN (
            'GRANTED',
            'DENIED',
            'UNKNOWN'
        )
    )
);


-- ============================================================
-- 2. SERVICES TABLE
-- ============================================================

CREATE TABLE IF NOT EXISTS services (

    service_id VARCHAR(20) PRIMARY KEY,

    service_name VARCHAR(150) NOT NULL UNIQUE,

    commission NUMERIC(12,2) NOT NULL,

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT check_service_commission
    CHECK (
        commission > 0
    )
);


-- ============================================================
-- 3. SERVICE HISTORY TABLE
-- ============================================================

CREATE TABLE IF NOT EXISTS service_history (

    history_id VARCHAR(30) PRIMARY KEY,

    customer_id VARCHAR(20) NOT NULL,

    service_id VARCHAR(20) NOT NULL,

    service_date DATE NOT NULL,

    status VARCHAR(20) NOT NULL,

    commission NUMERIC(12,2) NOT NULL,

    period VARCHAR(20) NOT NULL,

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_history_customer
    FOREIGN KEY (customer_id)
    REFERENCES customers(customer_id),

    CONSTRAINT fk_history_service
    FOREIGN KEY (service_id)
    REFERENCES services(service_id),

    CONSTRAINT check_history_status
    CHECK (
        status IN (
            'COMPLETED',
            'FAILED'
        )
    ),

    CONSTRAINT check_history_commission
    CHECK (
        (status = 'COMPLETED' AND commission > 0)
        OR
        (status = 'FAILED' AND commission = 0)
    )
);


-- ============================================================
-- 4. SERVICE REQUESTS TABLE
-- ============================================================

CREATE TABLE IF NOT EXISTS service_requests (

    request_id VARCHAR(20) PRIMARY KEY,

    customer_id VARCHAR(20) NOT NULL,

    service_id VARCHAR(20) NOT NULL,

    request_date DATE NOT NULL,

    due_date DATE NOT NULL,

    resolved_date DATE,

    status VARCHAR(20) NOT NULL,

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_request_customer
    FOREIGN KEY (customer_id)
    REFERENCES customers(customer_id),

    CONSTRAINT fk_request_service
    FOREIGN KEY (service_id)
    REFERENCES services(service_id),

    CONSTRAINT check_request_status
    CHECK (
        status IN (
            'PENDING',
            'RESOLVED',
            'ESCALATED'
        )
    ),

    CONSTRAINT check_request_due_date
    CHECK (
        due_date >= request_date
    ),

    CONSTRAINT check_resolution_date
    CHECK (
        resolved_date IS NULL
        OR
        resolved_date >= request_date
    ),

    CONSTRAINT check_request_resolution
    CHECK (
        (status = 'RESOLVED' AND resolved_date IS NOT NULL)
        OR
        (
            status IN ('PENDING', 'ESCALATED')
            AND resolved_date IS NULL
        )
    )
);


-- ============================================================
-- 5. BUSINESS GOALS TABLE
-- ============================================================

CREATE TABLE IF NOT EXISTS business_goals (

    goal_id VARCHAR(20) PRIMARY KEY,

    goal_name VARCHAR(150) NOT NULL,

    metric VARCHAR(100) NOT NULL,

    baseline_value NUMERIC(12,2) NOT NULL,

    target_value NUMERIC(12,2) NOT NULL,

    comparison VARCHAR(5) NOT NULL,

    unit VARCHAR(20) NOT NULL,

    start_date DATE NOT NULL,

    end_date DATE NOT NULL,

    required_improvement NUMERIC(12,2) NOT NULL,

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT check_goal_baseline
    CHECK (
        baseline_value >= 0
    ),

    CONSTRAINT check_goal_target
    CHECK (
        target_value >= 0
    ),

    CONSTRAINT check_goal_comparison
    CHECK (
        comparison IN ('>=', '<=')
    ),

    CONSTRAINT check_goal_unit
    CHECK (
        unit IN ('INR', 'COUNT')
    ),

    CONSTRAINT check_goal_dates
    CHECK (
        end_date >= start_date
    ),

    CONSTRAINT check_goal_improvement
    CHECK (
        required_improvement >= 0
    ),

    CONSTRAINT unique_goal_period
    UNIQUE (
        metric,
        start_date,
        end_date
    )
);


-- ============================================================
-- 6. OPERATING POLICIES TABLE
-- ============================================================

CREATE TABLE IF NOT EXISTS operating_policies (

    policy_id VARCHAR(20) NOT NULL,

    title VARCHAR(200) NOT NULL,

    version INTEGER NOT NULL,

    category VARCHAR(100) NOT NULL,

    status VARCHAR(20) NOT NULL,

    effective_date DATE NOT NULL,

    expiry_date DATE NOT NULL,

    approved_by VARCHAR(150) NOT NULL,

    description TEXT NOT NULL,

    rules JSONB NOT NULL,

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (
        policy_id,
        version
    ),

    CONSTRAINT check_policy_version
    CHECK (
        version > 0
    ),

    CONSTRAINT check_policy_status
    CHECK (
        status IN (
            'APPROVED',
            'DRAFT',
            'RETIRED'
        )
    ),

    CONSTRAINT check_policy_dates
    CHECK (
        expiry_date >= effective_date
    ),

    CONSTRAINT check_policy_rules
    CHECK (
        jsonb_typeof(rules) = 'array'
        AND rules <> '[]'::jsonb
    )
);


-- ============================================================
-- 7. DATABASE INDEXES
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_history_customer_date
ON service_history(customer_id, service_date);


CREATE INDEX IF NOT EXISTS idx_history_service_date
ON service_history(service_date);


CREATE INDEX IF NOT EXISTS idx_history_service
ON service_history(service_id);


CREATE INDEX IF NOT EXISTS idx_requests_status_due
ON service_requests(status, due_date);


CREATE INDEX IF NOT EXISTS idx_requests_customer
ON service_requests(customer_id);


CREATE INDEX IF NOT EXISTS idx_policies_category_status
ON operating_policies(category, status);