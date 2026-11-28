-- ============================================================================
-- MAZI GRAMPANCHAYAT — OPTIONAL CLOUD SEED (AWASARI KHURD PILOT VILLAGE)
-- Note: Local SQLite automatically seeds identical demo data on first run.
-- ============================================================================

INSERT INTO village_profile (village_name_en, village_name_mr, taluka_en, taluka_mr, district_en, district_mr, pincode, total_wards, helpline_phone)
VALUES ('Awasari Khurd', 'अवसरी खुर्द', 'Ambegaon', 'आंबेगाव', 'Pune', 'पुणे', '412405', 6, '+91 2133 224100')
ON CONFLICT DO NOTHING;
