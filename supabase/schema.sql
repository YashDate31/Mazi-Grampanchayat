-- ============================================================================
-- MAZI GRAMPANCHAYAT — SHARED SUPABASE POSTGRESQL + PGVECTOR SCHEMA (₹0 FREE TIER)
-- Shared by:
--   1. Official Admin Desktop Software (Python + PySide6)
--   2. Villager Mobile Web App (React + Vite + TypeScript + Tailwind v4)
--   3. Central AI & 2-Way SMS Worker (FastAPI + Gemini Free Tier + Android SMS)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "vector";

-- ----------------------------------------------------------------------------
-- 1. ENUMS
-- ----------------------------------------------------------------------------
DO $$ BEGIN
    CREATE TYPE user_role AS ENUM ('citizen', 'staff', 'gram_sevak', 'sarpanch', 'admin');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE complaint_category AS ENUM (
        'Road', 'Water Supply', 'Street Light', 'Sanitation',
        'Drainage', 'Environment', 'Animal Control', 'Other'
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE complaint_priority AS ENUM ('Low', 'Medium', 'High', 'Urgent');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE complaint_status AS ENUM ('Pending', 'In Progress', 'Resolved', 'Rejected');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE work_status AS ENUM ('Tendering', 'In Progress', 'Completed', 'Delayed');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE notice_channel AS ENUM ('Portal', 'SMS', 'WhatsApp', 'Both');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE notice_status AS ENUM ('Draft', 'Scheduled', 'Sent', 'Failed');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE certificate_type AS ENUM (
        'Birth Certificate', 'Death Certificate', 'Domicile Certificate',
        'Income Certificate', 'Residence Certificate', 'Marriage Certificate'
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE certificate_status AS ENUM ('Pending', 'Under Review', 'Approved', 'Rejected');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE waste_status AS ENUM ('Pending', 'In Progress', 'Completed');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ----------------------------------------------------------------------------
-- 2. UPDATED_AT TRIGGER
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ----------------------------------------------------------------------------
-- 3. CORE TABLES
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS village_profile (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    village_name_en TEXT NOT NULL DEFAULT 'Awasari Khurd',
    village_name_mr TEXT NOT NULL DEFAULT 'अवसरी खुर्द',
    taluka_en TEXT NOT NULL DEFAULT 'Ambegaon',
    taluka_mr TEXT NOT NULL DEFAULT 'आंबेगाव',
    district_en TEXT NOT NULL DEFAULT 'Pune',
    district_mr TEXT NOT NULL DEFAULT 'पुणे',
    pincode TEXT DEFAULT '412405',
    total_wards INT NOT NULL DEFAULT 6,
    helpline_phone TEXT DEFAULT '+91 2133 224100',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    phone TEXT UNIQUE,
    role user_role NOT NULL DEFAULT 'citizen',
    department TEXT,
    ward INT CHECK (ward BETWEEN 1 AND 20),
    preferred_lang TEXT NOT NULL DEFAULT 'mr' CHECK (preferred_lang IN ('mr', 'en', 'hi')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS complaints (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ticket_number TEXT NOT NULL UNIQUE,
    citizen_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    citizen_name TEXT NOT NULL,
    citizen_phone TEXT NOT NULL,
    citizen_preferred_lang TEXT NOT NULL DEFAULT 'mr' CHECK (citizen_preferred_lang IN ('mr', 'en', 'hi')),
    ward INT NOT NULL CHECK (ward BETWEEN 1 AND 20),
    location_text TEXT NOT NULL,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    category complaint_category NOT NULL DEFAULT 'Other',
    title TEXT NOT NULL,
    title_mr TEXT,
    description TEXT NOT NULL,
    description_mr TEXT,
    photo_urls TEXT[] NOT NULL DEFAULT '{}',
    after_photo_urls TEXT[] NOT NULL DEFAULT '{}',
    citizen_verified BOOLEAN,
    priority complaint_priority NOT NULL DEFAULT 'Medium',
    status complaint_status NOT NULL DEFAULT 'Pending',
    assigned_department TEXT,
    assigned_staff_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    sla_deadline TIMESTAMPTZ NOT NULL,
    resolved_at TIMESTAMPTZ,
    resolution_notes TEXT,
    citizen_rating INT CHECK (citizen_rating BETWEEN 1 AND 5),
    citizen_feedback TEXT,
    ai_summary_en TEXT,
    ai_summary_mr TEXT,
    ai_reasoning TEXT,
    is_ai_triaged BOOLEAN NOT NULL DEFAULT FALSE,
    embedding vector(768),
    source_channel TEXT NOT NULL DEFAULT 'admin' CHECK (source_channel IN ('admin', 'web', 'sms', 'whatsapp')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_complaints_status_ward ON complaints(status, ward);
CREATE INDEX IF NOT EXISTS idx_complaints_sla ON complaints(sla_deadline) WHERE status IN ('Pending', 'In Progress');
CREATE INDEX IF NOT EXISTS idx_complaints_embedding ON complaints USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS complaint_timeline (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    complaint_id UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    status complaint_status NOT NULL,
    stage_title_en TEXT NOT NULL,
    stage_title_mr TEXT NOT NULL,
    note TEXT,
    actor_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    actor_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_timeline_complaint ON complaint_timeline(complaint_id, created_at);

CREATE TABLE IF NOT EXISTS works (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_code TEXT NOT NULL UNIQUE,
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    location_text TEXT NOT NULL,
    ward INT NOT NULL CHECK (ward BETWEEN 1 AND 20),
    department TEXT NOT NULL,
    contractor_name TEXT,
    estimated_cost NUMERIC(14, 2) NOT NULL CHECK (estimated_cost >= 0),
    amount_spent NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (amount_spent >= 0),
    financial_year TEXT NOT NULL DEFAULT '2026-27',
    start_date DATE NOT NULL,
    expected_end_date DATE NOT NULL,
    actual_end_date DATE,
    progress_percent INT NOT NULL DEFAULT 0 CHECK (progress_percent BETWEEN 0 AND 100),
    status work_status NOT NULL DEFAULT 'Tendering',
    photo_urls TEXT[] NOT NULL DEFAULT '{}',
    verified_votes INT NOT NULL DEFAULT 0,
    flagged_votes INT NOT NULL DEFAULT 0,
    created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Privacy rule: required_documents_* are plain-text checklists ONLY (never store ID numbers)
CREATE TABLE IF NOT EXISTS schemes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name_en TEXT NOT NULL,
    name_mr TEXT NOT NULL,
    category TEXT NOT NULL,
    department TEXT NOT NULL,
    description_en TEXT NOT NULL,
    description_mr TEXT NOT NULL,
    eligibility_en TEXT NOT NULL,
    eligibility_mr TEXT NOT NULL,
    eligibility_tags TEXT[] NOT NULL DEFAULT '{}',
    benefit_amount_text TEXT NOT NULL,
    required_documents_en TEXT[] NOT NULL DEFAULT '{}',
    required_documents_mr TEXT[] NOT NULL DEFAULT '{}',
    application_url TEXT,
    applications_count INT NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    embedding vector(768),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS notices (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    body_en TEXT NOT NULL,
    body_mr TEXT NOT NULL,
    sms_text_mr TEXT,
    sms_text_en TEXT,
    category TEXT NOT NULL DEFAULT 'General',
    target_audience TEXT NOT NULL DEFAULT 'All Villagers',
    channel notice_channel NOT NULL DEFAULT 'Both',
    status notice_status NOT NULL DEFAULT 'Sent',
    is_urgent BOOLEAN NOT NULL DEFAULT FALSE,
    scheduled_at TIMESTAMPTZ,
    sent_at TIMESTAMPTZ,
    embedding vector(768),
    created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 4. PHASE 2-3 SCAFFOLDED TABLES
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS certificate_applications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    application_no TEXT NOT NULL UNIQUE,
    citizen_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    applicant_name TEXT NOT NULL,
    applicant_phone TEXT NOT NULL,
    ward INT CHECK (ward BETWEEN 1 AND 20),
    certificate_type certificate_type NOT NULL,
    submitted_doc_checklist TEXT[] NOT NULL DEFAULT '{}',
    status certificate_status NOT NULL DEFAULT 'Pending',
    sla_deadline TIMESTAMPTZ,
    remarks TEXT,
    reviewed_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS financial_transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    financial_year TEXT NOT NULL DEFAULT '2026-27',
    tx_type TEXT NOT NULL CHECK (tx_type IN ('income', 'expense')),
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    title_mr TEXT,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    tx_date DATE NOT NULL,
    work_id UUID REFERENCES works(id) ON DELETE SET NULL,
    reference_no TEXT,
    created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS waste_schedules (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ward INT NOT NULL CHECK (ward BETWEEN 1 AND 20),
    area_name TEXT NOT NULL,
    collection_time TEXT NOT NULL,
    assigned_worker TEXT NOT NULL,
    vehicle_number TEXT,
    status waste_status NOT NULL DEFAULT 'Pending',
    schedule_date DATE NOT NULL DEFAULT CURRENT_DATE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS gram_sabha_meetings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    meeting_type TEXT NOT NULL DEFAULT 'Gram Sabha' CHECK (meeting_type IN ('Gram Sabha', 'Committee')),
    meeting_date TIMESTAMPTZ NOT NULL,
    venue TEXT NOT NULL DEFAULT 'Gram Panchayat Hall',
    agenda_items TEXT[] NOT NULL DEFAULT '{}',
    resolutions_summary TEXT,
    attendance_count INT DEFAULT 0,
    is_past BOOLEAN NOT NULL DEFAULT FALSE,
    created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sms_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    direction TEXT NOT NULL DEFAULT 'outbound' CHECK (direction IN ('outbound', 'inbound')),
    phone_number TEXT NOT NULL,
    message_body TEXT NOT NULL,
    event_type TEXT NOT NULL,
    adapter_used TEXT NOT NULL,
    delivery_status TEXT NOT NULL DEFAULT 'sent',
    related_entity_type TEXT,
    related_entity_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS utility_status (
    id TEXT PRIMARY KEY,
    label_en TEXT NOT NULL,
    label_mr TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Normal',
    detail_en TEXT NOT NULL DEFAULT '',
    detail_mr TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 5. ATTACH UPDATED_AT TRIGGERS
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_village_updated ON village_profile;
CREATE TRIGGER trg_village_updated BEFORE UPDATE ON village_profile FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_profiles_updated ON profiles;
CREATE TRIGGER trg_profiles_updated BEFORE UPDATE ON profiles FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_complaints_updated ON complaints;
CREATE TRIGGER trg_complaints_updated BEFORE UPDATE ON complaints FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_works_updated ON works;
CREATE TRIGGER trg_works_updated BEFORE UPDATE ON works FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_schemes_updated ON schemes;
CREATE TRIGGER trg_schemes_updated BEFORE UPDATE ON schemes FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_notices_updated ON notices;
CREATE TRIGGER trg_notices_updated BEFORE UPDATE ON notices FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_certs_updated ON certificate_applications;
CREATE TRIGGER trg_certs_updated BEFORE UPDATE ON certificate_applications FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_finance_updated ON financial_transactions;
CREATE TRIGGER trg_finance_updated BEFORE UPDATE ON financial_transactions FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_waste_updated ON waste_schedules;
CREATE TRIGGER trg_waste_updated BEFORE UPDATE ON waste_schedules FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_sabha_updated ON gram_sabha_meetings;
CREATE TRIGGER trg_sabha_updated BEFORE UPDATE ON gram_sabha_meetings FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ----------------------------------------------------------------------------
-- 6. PGVECTOR RPC FOR DUPLICATE COMPLAINT DETECTION
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION match_similar_complaints(
    query_embedding vector(768),
    target_ward INT,
    match_threshold FLOAT DEFAULT 0.78,
    days_back INT DEFAULT 14,
    match_count INT DEFAULT 5
)
RETURNS TABLE (
    id UUID,
    ticket_number TEXT,
    title TEXT,
    status complaint_status,
    ward INT,
    similarity FLOAT,
    created_at TIMESTAMPTZ
)
LANGUAGE SQL STABLE AS $$
    SELECT
        c.id,
        c.ticket_number,
        c.title,
        c.status,
        c.ward,
        1 - (c.embedding <=> query_embedding) AS similarity,
        c.created_at
    FROM complaints c
    WHERE c.ward = target_ward
      AND c.status IN ('Pending', 'In Progress')
      AND c.created_at >= NOW() - make_interval(days => days_back)
      AND c.embedding IS NOT NULL
      AND 1 - (c.embedding <=> query_embedding) >= match_threshold
    ORDER BY c.embedding <=> query_embedding
    LIMIT match_count;
$$;

-- ----------------------------------------------------------------------------
-- 7. ROW LEVEL SECURITY (RLS)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION is_panchayat_official()
RETURNS BOOLEAN LANGUAGE SQL STABLE SECURITY DEFINER AS $$
    SELECT EXISTS (
        SELECT 1 FROM profiles
        WHERE id = auth.uid()
          AND role IN ('staff', 'gram_sevak', 'sarpanch', 'admin')
          AND is_active = TRUE
    );
$$;

CREATE OR REPLACE FUNCTION is_senior_official()
RETURNS BOOLEAN LANGUAGE SQL STABLE SECURITY DEFINER AS $$
    SELECT EXISTS (
        SELECT 1 FROM profiles
        WHERE id = auth.uid()
          AND role IN ('gram_sevak', 'sarpanch', 'admin')
          AND is_active = TRUE
    );
$$;

ALTER TABLE village_profile ENABLE ROW LEVEL SECURITY;
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE complaints ENABLE ROW LEVEL SECURITY;
ALTER TABLE complaint_timeline ENABLE ROW LEVEL SECURITY;
ALTER TABLE works ENABLE ROW LEVEL SECURITY;
ALTER TABLE schemes ENABLE ROW LEVEL SECURITY;
ALTER TABLE notices ENABLE ROW LEVEL SECURITY;
ALTER TABLE certificate_applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE financial_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE waste_schedules ENABLE ROW LEVEL SECURITY;
ALTER TABLE gram_sabha_meetings ENABLE ROW LEVEL SECURITY;
ALTER TABLE sms_logs ENABLE ROW LEVEL SECURITY;

-- Public transparency reads for Villager PWA
CREATE POLICY "Public read village" ON village_profile FOR SELECT USING (TRUE);
CREATE POLICY "Public read works" ON works FOR SELECT USING (TRUE);
CREATE POLICY "Public read active schemes" ON schemes FOR SELECT USING (is_active = TRUE OR is_panchayat_official());
CREATE POLICY "Public read sent notices" ON notices FOR SELECT USING (status = 'Sent' OR is_panchayat_official());
CREATE POLICY "Public read finance" ON financial_transactions FOR SELECT USING (TRUE);
CREATE POLICY "Public read waste" ON waste_schedules FOR SELECT USING (TRUE);
CREATE POLICY "Public read gram sabha" ON gram_sabha_meetings FOR SELECT USING (TRUE);
CREATE POLICY "Public read complaints" ON complaints FOR SELECT USING (TRUE);
CREATE POLICY "Public read timeline" ON complaint_timeline FOR SELECT USING (TRUE);

-- Mutations
CREATE POLICY "Authenticated insert complaints" ON complaints FOR INSERT WITH CHECK (auth.role() = 'authenticated');
CREATE POLICY "Officials manage complaints" ON complaints FOR UPDATE USING (is_panchayat_official());
CREATE POLICY "Senior delete complaints" ON complaints FOR DELETE USING (is_senior_official());
CREATE POLICY "Insert timeline" ON complaint_timeline FOR INSERT WITH CHECK (is_panchayat_official() OR auth.role() = 'authenticated');

CREATE POLICY "Own or official read certs" ON certificate_applications FOR SELECT USING (citizen_id = auth.uid() OR is_panchayat_official());
CREATE POLICY "Apply certs" ON certificate_applications FOR INSERT WITH CHECK (citizen_id = auth.uid() OR is_panchayat_official());
CREATE POLICY "Officials update certs" ON certificate_applications FOR UPDATE USING (is_panchayat_official());

CREATE POLICY "Read own or official profiles" ON profiles FOR SELECT USING (id = auth.uid() OR is_panchayat_official());
CREATE POLICY "Update own or senior profiles" ON profiles FOR UPDATE USING (id = auth.uid() OR is_senior_official());

CREATE POLICY "Officials manage works" ON works FOR ALL USING (is_panchayat_official());
CREATE POLICY "Officials manage schemes" ON schemes FOR ALL USING (is_panchayat_official());
CREATE POLICY "Officials manage notices" ON notices FOR ALL USING (is_panchayat_official());
CREATE POLICY "Officials manage finance" ON financial_transactions FOR ALL USING (is_senior_official());
CREATE POLICY "Officials manage waste" ON waste_schedules FOR ALL USING (is_panchayat_official());
CREATE POLICY "Officials manage sabha" ON gram_sabha_meetings FOR ALL USING (is_panchayat_official());
CREATE POLICY "Officials read sms logs" ON sms_logs FOR SELECT USING (is_panchayat_official());
CREATE POLICY "Officials insert sms logs" ON sms_logs FOR INSERT WITH CHECK (is_panchayat_official());

-- Villager Web Accounts (Voter ID + optional photo + Admin approval)
CREATE TABLE IF NOT EXISTS citizen_accounts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    full_name TEXT NOT NULL,
    voter_id TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    phone TEXT DEFAULT '',
    ward INT NOT NULL DEFAULT 1,
    photo_data_url TEXT DEFAULT '',
    approval_status TEXT NOT NULL DEFAULT 'Pending' CHECK (approval_status IN ('Pending', 'Approved', 'Rejected')),
    rejection_reason TEXT DEFAULT '',
    reviewed_by TEXT DEFAULT '',
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Emergency Directory (Hospital, Govt Hospital, Police, Fire Brigade, On-Call Doctor)
CREATE TABLE IF NOT EXISTS emergency_services (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name_en TEXT NOT NULL,
    name_mr TEXT NOT NULL,
    category TEXT NOT NULL,
    contact_number TEXT NOT NULL,
    secondary_number TEXT DEFAULT '',
    address TEXT DEFAULT '',
    ward INT NOT NULL DEFAULT 0,
    availability TEXT NOT NULL DEFAULT '24x7',
    notes TEXT DEFAULT '',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Digital Document Signing Requests (Sarpanch / Gram Sevak / Talathi E-Sign Desk)
CREATE TABLE IF NOT EXISTS document_sign_requests (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    request_no TEXT NOT NULL UNIQUE,
    citizen_name TEXT NOT NULL,
    citizen_phone TEXT NOT NULL,
    ward INT NOT NULL DEFAULT 1,
    document_title TEXT NOT NULL,
    signatory_role TEXT NOT NULL DEFAULT 'Sarpanch',
    citizen_notes TEXT DEFAULT '',
    original_doc_name TEXT DEFAULT '',
    original_doc_data_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Signed', 'Rejected')),
    signed_doc_data_url TEXT DEFAULT '',
    signed_by_name TEXT DEFAULT '',
    official_remarks TEXT DEFAULT '',
    signature_hash TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Extensions to certificate_applications for document proof upload & signed PDF generation
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS uploaded_docs JSONB NOT NULL DEFAULT '[]'::JSONB;
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS doc_verification_notes TEXT DEFAULT '';
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS verified_by TEXT DEFAULT '';
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS issued_pdf_data_url TEXT DEFAULT '';
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS issued_qr_token TEXT DEFAULT '';
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS signed_at TIMESTAMPTZ;
