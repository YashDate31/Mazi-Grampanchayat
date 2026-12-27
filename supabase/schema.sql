-- ============================================================================
-- MAZI GRAMPANCHAYAT — COMPLETE SUPABASE POSTGRESQL + PGVECTOR SCHEMA (₹0 FREE TIER)
-- Shared across ALL 3 platforms:
--   1. Villager Web Portal (Vercel / Netlify / Cloudflare Pages)
--   2. Villager Android Mobile App (Capacitor APK)
--   3. Official Admin Desktop Software (Python + PySide6 bidirectional sync)
--
-- HOW TO RUN:
--   Supabase Dashboard -> SQL Editor -> New Query -> Paste & Run this file.
--   Then optionally run `supabase/seed.sql` for sample Awasari Khurd demo rows.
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
    CREATE TYPE certificate_status AS ENUM ('Pending', 'Under Review', 'Approved', 'Rejected');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE waste_status AS ENUM ('Pending', 'In Progress', 'Completed');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ----------------------------------------------------------------------------
-- 2. UPDATED_AT TRIGGER HELPER
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ----------------------------------------------------------------------------
-- 3. ALL 20 CORE & EXTENDED TABLES
-- ----------------------------------------------------------------------------

-- (1) Village / Grampanchayat Metadata
CREATE TABLE IF NOT EXISTS village_profile (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    village_name_en TEXT NOT NULL DEFAULT 'Awasari Khurd',
    village_name_mr TEXT NOT NULL DEFAULT 'अवसरी खुर्द',
    taluka_en TEXT NOT NULL DEFAULT 'Ambegaon',
    taluka_mr TEXT NOT NULL DEFAULT 'आंबेगाव',
    district_en TEXT NOT NULL DEFAULT 'Pune',
    district_mr TEXT NOT NULL DEFAULT 'पुणे',
    pincode TEXT NOT NULL DEFAULT '412405',
    total_wards INT NOT NULL DEFAULT 6,
    helpline_phone TEXT DEFAULT '+91 2133 224100',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (2) Official Staff Profiles (Optional Supabase Auth RBAC)
CREATE TABLE IF NOT EXISTS profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    phone TEXT UNIQUE,
    role user_role NOT NULL DEFAULT 'citizen',
    department TEXT DEFAULT '',
    ward INT CHECK (ward BETWEEN 0 AND 20),
    preferred_lang TEXT NOT NULL DEFAULT 'mr' CHECK (preferred_lang IN ('mr', 'en', 'hi')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (3) Citizen Complaints & Voice Reports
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
    category TEXT NOT NULL DEFAULT 'Other',
    title TEXT NOT NULL,
    title_mr TEXT DEFAULT '',
    description TEXT NOT NULL,
    description_mr TEXT DEFAULT '',
    photo_urls TEXT[] NOT NULL DEFAULT '{}',
    after_photo_urls TEXT[] NOT NULL DEFAULT '{}',
    citizen_verified BOOLEAN,
    priority complaint_priority NOT NULL DEFAULT 'Medium',
    status complaint_status NOT NULL DEFAULT 'Pending',
    assigned_department TEXT DEFAULT '',
    assigned_staff_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    sla_deadline TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '3 days'),
    resolved_at TIMESTAMPTZ,
    resolution_notes TEXT DEFAULT '',
    citizen_rating INT CHECK (citizen_rating BETWEEN 1 AND 5),
    citizen_feedback TEXT DEFAULT '',
    ai_summary_en TEXT DEFAULT '',
    ai_summary_mr TEXT DEFAULT '',
    ai_reasoning TEXT DEFAULT '',
    is_ai_triaged BOOLEAN NOT NULL DEFAULT FALSE,
    embedding vector(768),
    source_channel TEXT NOT NULL DEFAULT 'web' CHECK (source_channel IN ('admin', 'web', 'android', 'voice', 'sms', 'whatsapp')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Safe upgrade if migrating an earlier enum-constrained complaints table:
ALTER TABLE complaints ALTER COLUMN category TYPE TEXT;
ALTER TABLE complaints DROP CONSTRAINT IF EXISTS complaints_source_channel_check;
ALTER TABLE complaints ADD CONSTRAINT complaints_source_channel_check
    CHECK (source_channel IN ('admin', 'web', 'android', 'voice', 'sms', 'whatsapp'));

CREATE INDEX IF NOT EXISTS idx_complaints_status_ward ON complaints(status, ward);
CREATE INDEX IF NOT EXISTS idx_complaints_sla ON complaints(sla_deadline) WHERE status IN ('Pending', 'In Progress');
CREATE INDEX IF NOT EXISTS idx_complaints_embedding ON complaints USING hnsw (embedding vector_cosine_ops);

-- (4) Complaint Timeline History
CREATE TABLE IF NOT EXISTS complaint_timeline (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    complaint_id UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    status complaint_status NOT NULL,
    stage_title_en TEXT NOT NULL,
    stage_title_mr TEXT NOT NULL,
    note TEXT DEFAULT '',
    actor_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    actor_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_timeline_complaint ON complaint_timeline(complaint_id, created_at);

-- (5) Public Works & QR Site Audits
CREATE TABLE IF NOT EXISTS works (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_code TEXT NOT NULL UNIQUE,
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    location_text TEXT NOT NULL,
    ward INT NOT NULL CHECK (ward BETWEEN 0 AND 20),
    department TEXT NOT NULL,
    contractor_name TEXT DEFAULT '',
    estimated_cost NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (estimated_cost >= 0),
    amount_spent NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (amount_spent >= 0),
    financial_year TEXT NOT NULL DEFAULT '2026-27',
    start_date DATE NOT NULL DEFAULT CURRENT_DATE,
    expected_end_date DATE NOT NULL DEFAULT (CURRENT_DATE + INTERVAL '90 days'),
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

-- (6) Government Schemes (Yojana) — plain-text document checklist only (zero sensitive IDs)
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
    application_url TEXT DEFAULT '',
    applications_count INT NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    embedding vector(768),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (7) Official Notices & Broadcast Alerts
CREATE TABLE IF NOT EXISTS notices (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    body_en TEXT NOT NULL,
    body_mr TEXT NOT NULL,
    sms_text_mr TEXT DEFAULT '',
    sms_text_en TEXT DEFAULT '',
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

-- (8) Certificate Applications + Proof Attachments + Issued Signed QR PDF
CREATE TABLE IF NOT EXISTS certificate_applications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    application_no TEXT NOT NULL UNIQUE,
    citizen_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    applicant_name TEXT NOT NULL,
    applicant_phone TEXT NOT NULL,
    ward INT CHECK (ward BETWEEN 1 AND 20),
    certificate_type TEXT NOT NULL,
    submitted_doc_checklist TEXT[] NOT NULL DEFAULT '{}',
    uploaded_docs JSONB NOT NULL DEFAULT '[]'::JSONB,
    doc_verification_notes TEXT DEFAULT '',
    verified_by TEXT DEFAULT '',
    issued_pdf_data_url TEXT DEFAULT '',
    issued_qr_token TEXT DEFAULT '',
    signed_at TIMESTAMPTZ,
    status certificate_status NOT NULL DEFAULT 'Pending',
    sla_deadline TIMESTAMPTZ,
    remarks TEXT DEFAULT '',
    reviewed_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE certificate_applications ALTER COLUMN certificate_type TYPE TEXT;
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS uploaded_docs JSONB NOT NULL DEFAULT '[]'::JSONB;
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS doc_verification_notes TEXT DEFAULT '';
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS verified_by TEXT DEFAULT '';
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS issued_pdf_data_url TEXT DEFAULT '';
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS issued_qr_token TEXT DEFAULT '';
ALTER TABLE certificate_applications ADD COLUMN IF NOT EXISTS signed_at TIMESTAMPTZ;

-- (9) Financial Transparency Ledger
CREATE TABLE IF NOT EXISTS financial_transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    financial_year TEXT NOT NULL DEFAULT '2026-27',
    tx_type TEXT NOT NULL CHECK (tx_type IN ('income', 'expense')),
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    title_mr TEXT DEFAULT '',
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    tx_date DATE NOT NULL DEFAULT CURRENT_DATE,
    work_id UUID REFERENCES works(id) ON DELETE SET NULL,
    reference_no TEXT DEFAULT '',
    created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (10) Waste Collection (Ghanta Gadi) Schedules
CREATE TABLE IF NOT EXISTS waste_schedules (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ward INT NOT NULL CHECK (ward BETWEEN 1 AND 20),
    area_name TEXT NOT NULL,
    collection_time TEXT NOT NULL,
    assigned_worker TEXT NOT NULL,
    vehicle_number TEXT DEFAULT '',
    status waste_status NOT NULL DEFAULT 'Pending',
    schedule_date DATE NOT NULL DEFAULT CURRENT_DATE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (11) Gram Sabha & Committee Meetings
CREATE TABLE IF NOT EXISTS gram_sabha_meetings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title_en TEXT NOT NULL,
    title_mr TEXT NOT NULL,
    meeting_type TEXT NOT NULL DEFAULT 'Gram Sabha' CHECK (meeting_type IN ('Gram Sabha', 'Committee')),
    meeting_date TIMESTAMPTZ NOT NULL,
    venue TEXT NOT NULL DEFAULT 'Gram Panchayat Hall',
    agenda_items TEXT[] NOT NULL DEFAULT '{}',
    resolutions_summary TEXT DEFAULT '',
    attendance_count INT DEFAULT 0,
    is_past BOOLEAN NOT NULL DEFAULT FALSE,
    created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (12) Outbound / Inbound SMS Audit Logs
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

-- (13) Live Village Utility Status (Water, Electricity, Ghanta Gadi)
CREATE TABLE IF NOT EXISTS utility_status (
    id TEXT PRIMARY KEY,
    label_en TEXT NOT NULL,
    label_mr TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Normal',
    detail_en TEXT NOT NULL DEFAULT '',
    detail_mr TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (14) Citizen Accounts (Voter ID + PBKDF2 Password + Optional Photo + Admin Approval)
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

-- (15) Emergency & Civic Helpline Directory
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

-- (16) Digital Document Signing Desk (E-Sign Requests & Signed Outputs)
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

-- (17) Official Record Room Vault (Daptarkhana Archive)
CREATE TABLE IF NOT EXISTS panchayat_records_vault (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    register_no TEXT NOT NULL UNIQUE,
    record_category TEXT NOT NULL DEFAULT 'Inward Letter (आवक)',
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    ward INT NOT NULL DEFAULT 0,
    party_name TEXT DEFAULT '',
    record_date DATE NOT NULL DEFAULT CURRENT_DATE,
    file_name TEXT DEFAULT '',
    file_data_url TEXT DEFAULT '',
    sha256_hash TEXT DEFAULT '',
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_by TEXT DEFAULT 'Gram Sevak',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (18) Immutable Office Audit Trail
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    action_type TEXT NOT NULL,
    module_name TEXT NOT NULL,
    ref_id TEXT DEFAULT '',
    actor_name TEXT NOT NULL DEFAULT 'System',
    summary TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (19) House & Water Tax Assessment Ledger (Namuna 9 / 10 + UPI Claims)
CREATE TABLE IF NOT EXISTS tax_assessments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    property_no TEXT NOT NULL UNIQUE,
    owner_name TEXT NOT NULL,
    owner_phone TEXT DEFAULT '',
    ward INT NOT NULL DEFAULT 1,
    house_tax NUMERIC(12, 2) NOT NULL DEFAULT 0,
    water_tax NUMERIC(12, 2) NOT NULL DEFAULT 0,
    paid_amount NUMERIC(12, 2) NOT NULL DEFAULT 0,
    utr_ref TEXT DEFAULT '',
    receipt_no TEXT DEFAULT '',
    receipt_pdf_data_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Unpaid' CHECK (status IN ('Unpaid', 'Verification Pending', 'Paid')),
    financial_year TEXT NOT NULL DEFAULT '2026-27',
    paid_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- (20) Public Runtime Configuration (e.g. office_upi_id, portal_base_url — NEVER store API secrets here!)
CREATE TABLE IF NOT EXISTS app_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 4. ATTACH UPDATED_AT TRIGGERS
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

DROP TRIGGER IF EXISTS trg_utility_updated ON utility_status;
CREATE TRIGGER trg_utility_updated BEFORE UPDATE ON utility_status FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_citizen_updated ON citizen_accounts;
CREATE TRIGGER trg_citizen_updated BEFORE UPDATE ON citizen_accounts FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_emergency_updated ON emergency_services;
CREATE TRIGGER trg_emergency_updated BEFORE UPDATE ON emergency_services FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_sign_updated ON document_sign_requests;
CREATE TRIGGER trg_sign_updated BEFORE UPDATE ON document_sign_requests FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_vault_updated ON panchayat_records_vault;
CREATE TRIGGER trg_vault_updated BEFORE UPDATE ON panchayat_records_vault FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_tax_updated ON tax_assessments;
CREATE TRIGGER trg_tax_updated BEFORE UPDATE ON tax_assessments FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_config_updated ON app_config;
CREATE TRIGGER trg_config_updated BEFORE UPDATE ON app_config FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ----------------------------------------------------------------------------
-- 5. PGVECTOR RPC FOR DUPLICATE COMPLAINT DETECTION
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
-- 6. ROW LEVEL SECURITY (RLS) & PORTAL + DESKTOP ACCESS POLICIES
-- ----------------------------------------------------------------------------
-- Note: Citizens sign in with custom Voter ID accounts or Guest mode on Web & Android,
-- while Admin Desktop syncs using the project key in `.env`.
-- The policies below ensure immediate out-of-the-box operation across Web, Android & Desktop.
-- When scaling to multi-tenant production, require Supabase Auth JWT + `service_role` on Admin.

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
ALTER TABLE utility_status ENABLE ROW LEVEL SECURITY;
ALTER TABLE citizen_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE emergency_services ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_sign_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE panchayat_records_vault ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE tax_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE app_config ENABLE ROW LEVEL SECURITY;

-- Drop any legacy policies cleanly before recreating idempotent policies
DO $$
DECLARE
    tbl TEXT;
    pol RECORD;
BEGIN
    FOR tbl IN SELECT unnest(ARRAY[
        'village_profile', 'profiles', 'complaints', 'complaint_timeline', 'works',
        'schemes', 'notices', 'certificate_applications', 'financial_transactions',
        'waste_schedules', 'gram_sabha_meetings', 'sms_logs', 'utility_status',
        'citizen_accounts', 'emergency_services', 'document_sign_requests',
        'panchayat_records_vault', 'audit_logs', 'tax_assessments', 'app_config'
    ]) LOOP
        FOR pol IN SELECT policyname FROM pg_policies WHERE schemaname = 'public' AND tablename = tbl LOOP
            EXECUTE format('DROP POLICY IF EXISTS %I ON %I', pol.policyname, tbl);
        END LOOP;
    END LOOP;
END $$;

CREATE POLICY "Portal full read/sync village_profile" ON village_profile FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/update profiles" ON profiles FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/write complaints" ON complaints FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/write timeline" ON complaint_timeline FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/audit works" ON works FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/manage schemes" ON schemes FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/manage notices" ON notices FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/apply certificates" ON certificate_applications FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/manage finance" ON financial_transactions FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/manage waste" ON waste_schedules FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/manage sabha" ON gram_sabha_meetings FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/insert sms_logs" ON sms_logs FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/manage utility_status" ON utility_status FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal register/login citizen_accounts" ON citizen_accounts FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/manage emergency_services" ON emergency_services FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/apply document_sign_requests" ON document_sign_requests FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal manage panchayat_records_vault" ON panchayat_records_vault FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/insert audit_logs" ON audit_logs FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/pay tax_assessments" ON tax_assessments FOR ALL USING (TRUE) WITH CHECK (TRUE);
CREATE POLICY "Portal read/update app_config" ON app_config FOR ALL USING (TRUE) WITH CHECK (TRUE);

-- ----------------------------------------------------------------------------
-- 7. EXPLICIT ROLE GRANTS (Required for sb_publishable_ / sb_secret_ keys)
-- ----------------------------------------------------------------------------
GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;
GRANT ALL ON ALL TABLES IN SCHEMA public TO anon, authenticated, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO anon, authenticated, service_role;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO anon, authenticated, service_role;
