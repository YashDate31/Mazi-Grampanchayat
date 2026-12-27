-- ============================================================================
-- MAZI GRAMPANCHAYAT — CLOUD SEED DATA (AWASARI KHURD PILOT VILLAGE)
-- Safe & idempotent: run AFTER `supabase/schema.sql` in Supabase SQL Editor.
-- Demo Citizen Account: Voter ID = MH20260001  |  Password = 1234
-- ============================================================================

INSERT INTO village_profile (id, village_name_en, village_name_mr, taluka_en, taluka_mr, district_en, district_mr, pincode, total_wards, helpline_phone)
VALUES ('11111111-1111-4111-8111-111111111101', 'Awasari Khurd', 'अवसरी खुर्द', 'Ambegaon', 'आंबेगाव', 'Pune', 'पुणे', '412405', 6, '+91 2133 224100')
ON CONFLICT (id) DO NOTHING;

INSERT INTO app_config (key, value) VALUES
('office_upi_id', 'grampanchayat.awasari@sbi'),
('portal_base_url', 'https://mazi-grampanchayat.vercel.app')
ON CONFLICT (key) DO NOTHING;

INSERT INTO utility_status (id, label_en, label_mr, status, detail_en, detail_mr) VALUES
('water', 'Water Supply', 'पाणीपुरवठा', 'Normal', '6:30 AM – 8:30 AM supply regular across all wards.', 'सकाळी ६:३० ते ८:३० सर्व वॉर्डमध्ये नियमित पाणीपुरवठा सुरू.'),
('electricity', 'Electricity & Streetlights', 'वीज व पथदिवे', 'Normal', 'MSEDCL feeder active; Ward 1–4 LEDs operational.', 'महावितरण वीज पुरवठा सुरळीत; वॉर्ड १–४ पथदिवे सुरू.'),
('waste', 'Waste Van', 'कचरा गाडी', 'Normal', 'Ghantagadi MH-14-GP-101 currently serving Ward 2.', 'घंटागाडी MH-14-GP-101 सध्या वॉर्ड २ मध्ये सेवा देत आहे.')
ON CONFLICT (id) DO NOTHING;

-- Approved Demo Citizen (Voter ID: MH20260001 | Password: 1234)
INSERT INTO citizen_accounts (id, full_name, voter_id, password_hash, phone, ward, approval_status)
VALUES (
    '22222222-2222-4222-8222-222222222201',
    'अनिल शिवाजी पाटील',
    'MH20260001',
    'pbkdf2$c22f68e67ca24e6b$d4a7ad6d1f13f6a3061b607cf7866fe27bd7bf64c0b0a930e12d8068afbd647b',
    '+91 9876543210',
    3,
    'Approved'
)
ON CONFLICT (voter_id) DO NOTHING;

INSERT INTO emergency_services (id, name_en, name_mr, category, contact_number, secondary_number, address, ward, availability, notes) VALUES
('33333333-3333-4333-8333-333333333301', 'Primary Health Centre (Govt Hospital)', 'प्राथमिक आरोग्य केंद्र (शासकीय रुग्णालय)', 'Govt Hospital', '108', '+91 2133 224108', 'Near High School, Awasari Khurd', 1, '24x7 Emergency & OPD', 'Maternity, vaccination & trauma first-aid'),
('33333333-3333-4333-8333-333333333302', 'Manchar Police Station & Beat Chowki', 'मंचर पोलीस स्टेशन व गाव बीट चौकी', 'Police', '112', '+91 2133 223100', 'Main Chauk, Ambegaon Road', 2, '24x7 Emergency Response', 'Call 112 for immediate police dispatch'),
('33333333-3333-4333-8333-333333333303', 'Dr. Deshmukh Rural Clinic (On-Call)', 'डॉ. देशमुख ग्रामीण चिकित्सालय', 'Doctor', '+91 9822334455', '', 'Bazaar Peth, Ward 2', 2, '8:00 AM - 10:00 PM', 'General physician & emergency stabilization'),
('33333333-3333-4333-8333-333333333304', '108 Ambulance & Cardiac Van', '१०८ रुग्णवाहिका सेवा', 'Ambulance', '108', '+91 9765001108', 'Awasari Khurd Phata Stand', 1, '24x7 Free Service', 'Zero-cost emergency hospital transport'),
('33333333-3333-4333-8333-333333333305', 'Ambegaon Fire Brigade & Rescue', 'आंबेगाव अग्निशमन दल', 'Fire Brigade', '101', '+91 2133 223101', 'Panchayat Samiti Fire Station', 0, '24x7', 'Fire engine, water tanker & disaster rescue')
ON CONFLICT (id) DO NOTHING;

INSERT INTO complaints (id, ticket_number, citizen_name, citizen_phone, citizen_preferred_lang, ward, location_text, category, title, title_mr, description, description_mr, priority, status, assigned_department, source_channel) VALUES
('44444444-4444-4444-8444-444444444401', '#GP2026-0487', 'अनिल पाटील', '+91 9876543210', 'mr', 3, 'मंदिर चौकाजवळ, वॉर्ड ३', 'Street Light', 'LED Street light not working near Mandir Chowk', 'मंदिर चौकाजवळील एलईडी पथदिवे बंद आहेत', '3 LED street lights are off since Monday causing safety issue at night.', 'सोमवारपासून ३ एलईडी दिवे बंद असल्याने रात्री अंधार आहे.', 'High', 'In Progress', 'Electricity Dept.', 'web'),
('44444444-4444-4444-8444-444444444402', '#GP2026-0486', 'सुनिता पवार', '+91 9811223344', 'mr', 4, 'प्राथमिक शाळेजवळ, वॉर्ड ४', 'Water Supply', 'Drinking water supply stopped since morning', 'वॉर्ड ४ मध्ये सकाळपासून पाणीपुरवठा बंद आहे', 'No drinking water supply near primary school since 6 AM.', 'सकाळी ६ पासून शाळेजवळील भागात पाणी आलेले नाही.', 'Urgent', 'Pending', 'Water Dept.', 'web'),
('44444444-4444-4444-8444-444444444403', '#GP2026-0482', 'प्रमोद शिंदे', '+91 9855443322', 'mr', 1, 'मुख्य बाजार रस्ता, वॉर्ड १', 'Road', 'Main Bazaar Road pothole repaired', 'मुख्य बाजार रस्त्यावरील खड्डे बुजवले', 'Potholes near bazaar chowk filled cleanly.', 'बाजार चौकाजवळील रस्ता दुरुस्त करण्यात आला.', 'Medium', 'Resolved', 'Road Dept.', 'admin')
ON CONFLICT (ticket_number) DO NOTHING;

INSERT INTO works (id, work_code, title_en, title_mr, location_text, ward, department, contractor_name, estimated_cost, amount_spent, start_date, expected_end_date, progress_percent, status, verified_votes, flagged_votes) VALUES
('55555555-5555-4555-8555-555555555501', 'WRK-2026-01', 'Main Village Road Asphalting (1.2 km)', 'मुख्य गाव रस्ता डांबरीकरण (१.२ किमी)', 'Main Road, Ward 3', 3, 'Road Dept.', 'Shree Infra Works', 1850000, 1110000, '2026-08-15', '2026-12-20', 60, 'In Progress', 18, 1),
('55555555-5555-4555-8555-555555555502', 'WRK-2026-02', 'Overhead Water Tank Repairs & Pipeline', 'पाणी टाकी दुरुस्ती व मुख्य पाईपलाईन', 'Ward 4 Water Tank', 4, 'Water Dept.', 'Jal Shakti Associates', 820000, 815000, '2026-06-01', '2026-09-30', 100, 'Completed', 34, 0),
('55555555-5555-4555-8555-555555555503', 'WRK-2026-03', 'Solar LED Street Lights Phase II (45 Poles)', 'सौर एलईडी पथदिवे टप्पा २ (४५ खांब)', 'All Wards', 1, 'Electricity Dept.', 'Surya Urja Systems', 540000, 210000, '2026-09-10', '2026-12-30', 40, 'In Progress', 12, 0)
ON CONFLICT (work_code) DO NOTHING;

INSERT INTO schemes (id, name_en, name_mr, category, department, description_en, description_mr, eligibility_en, eligibility_mr, eligibility_tags, benefit_amount_text, required_documents_en, required_documents_mr, applications_count) VALUES
('66666666-6666-4666-8666-666666666601', 'PM Awas Yojana (Gramin)', 'प्रधानमंत्री आवास योजना (ग्रामीण)', 'Housing', 'Housing', 'Financial grant for pucca rural housing for homeless and kutcha house families.', 'कच्च्या घरातील किंवा बेघर ग्रामीण कुटुंबांना पक्के घर बांधण्यासाठी अनुदान.', 'SECC listed families without a pucca house', 'पक्के घर नसलेले ग्रामीण कुटुंब', ARRAY['Housing', 'BPL'], '₹1,20,000 + MGNREGA Wages', ARRAY['Job Card Copy', 'Income Proof', 'Gram Sabha Verification', 'Bank Account Passbook'], ARRAY['जॉब कार्ड प्रत', 'उत्पन्नाचा दाखला', 'ग्रामसभा शिफारस', 'बँक पासबुक प्रत'], 42),
('66666666-6666-4666-8666-666666666602', 'PM Kisan Samman Nidhi', 'पीएम किसान सन्मान निधी योजना', 'Agriculture', 'Agriculture', 'Annual direct income support for small and marginal landholding farmers.', 'अल्पभूधारक शेतकऱ्यांना वार्षिक थेट आर्थिक सहाय्य.', 'Farmers with cultivable agricultural land', 'शेतीयोग्य जमीन असलेले शेतकरी', ARRAY['Farmer', 'Agriculture'], '₹6,000 / year (3 installments)', ARRAY['7/12 Land Extract', '8A Extract', 'Bank Account Details', 'Mobile Number'], ARRAY['७/१२ उतारा', '८अ उतारा', 'बँक खाते तपशील', 'मोबाईल क्रमांक'], 186),
('66666666-6666-4666-8666-666666666603', 'Kusum Solar Pump Yojana', 'कुसुम सौर कृषिपंप योजना', 'Energy', 'Energy', 'Up to 90% subsidy for solar agricultural water pumps.', 'सौर ऊर्जा कृषिपंपासाठी ९०% पर्यंत शासकीय अनुदान.', 'Farmers needing off-grid irrigation pumps', 'सिंचनासाठी सौर पंप आवश्यक असलेले शेतकरी', ARRAY['Farmer', 'Solar'], 'Up to 90% Subsidy', ARRAY['7/12 Land Extract', 'Water Source Proof', 'Self-Declaration Form'], ARRAY['७/१२ उतारा', 'पाण्याच्या स्रोताचा पुरावा', 'स्वयंघोषणापत्र'], 29)
ON CONFLICT (id) DO NOTHING;

INSERT INTO notices (id, title_en, title_mr, body_en, body_mr, sms_text_mr, category, target_audience, channel, is_urgent, sent_at) VALUES
('77777777-7777-4777-8777-777777777701', 'Water Supply Maintenance Shutdown — Ward 3 & 4', 'पाणीपुरवठा दुरुस्ती सूचना — वॉर्ड ३ व ४', 'Due to main pipeline valve replacement, water supply in Ward 3 and 4 will remain closed tomorrow from 8:00 AM to 12:00 PM.', 'मुख्य पाईपलाईन व्हॉल्व्ह दुरुस्तीमुळे उद्या सकाळी ८ ते दुपारी १२ वाजेपर्यंत वॉर्ड ३ व ४ चा पाणीपुरवठा बंद राहील.', 'सूचना (अवसरी खुर्द): पाईपलाईन दुरुस्तीमुळे उद्या सकाळी 8 ते 12 वॉर्ड 3 व 4 पाणीपुरवठा बंद राहील.', 'Water Supply', 'Ward 3 & 4', 'Both', TRUE, NOW()),
('77777777-7777-4777-8777-777777777702', 'Special Gram Sabha Announcement', 'विशेष ग्रामसभा बैठक सूचना', 'All villagers are invited for Gram Sabha to review village development works and scheme beneficiaries.', 'गावातील विकासकामे व शासकीय योजनांच्या आढाव्यासाठी विशेष ग्रामसभेस सर्व ग्रामस्थांनी उपस्थित राहावे.', 'अवसरी खुर्द ग्रामसभा: दिनांक १५ रोजी सकाळी १०:३० वा. ग्रामपंचायत सभागृहात उपस्थित राहावे.', 'Gram Sabha', 'All Villagers', 'Both', FALSE, NOW())
ON CONFLICT (id) DO NOTHING;

INSERT INTO financial_transactions (id, tx_type, category, title, title_mr, amount, tx_date, reference_no) VALUES
('88888888-8888-4888-8888-888888888801', 'income', '15th Finance Commission', '15th Finance Commission Untied Grant Q2', '१५ वा वित्त आयोग निधी हप्ता २', 2500000, CURRENT_DATE - 30, 'FIN-15FC-2026'),
('88888888-8888-4888-8888-888888888802', 'expense', 'Road Construction', 'Main Road Asphalting Running Bill #1', 'मुख्य रस्ता डांबरीकरण बिल #१', 1110000, CURRENT_DATE - 15, 'BILL-RD-041'),
('88888888-8888-4888-8888-888888888803', 'income', 'House & Water Tax', 'Annual Property Tax Collection Batch #1', 'वार्षिक घरपट्टी व पाणीपट्टी संकलन', 450000, CURRENT_DATE - 10, 'TAX-COL-001')
ON CONFLICT (id) DO NOTHING;

INSERT INTO waste_schedules (id, ward, area_name, collection_time, assigned_worker, vehicle_number, status) VALUES
('99999999-9999-4999-8999-999999999901', 1, 'बाजार पेठ व मुख्य रस्ता', 'सकाळी ८:०० - १०:००', 'राजेश', 'MH-14-GP-101', 'Completed'),
('99999999-9999-4999-8999-999999999902', 2, 'शाळा व दत्त मंदिर परिसर', 'सकाळी ८:३० - १०:३०', 'सुनील', 'MH-14-GP-101', 'In Progress'),
('99999999-9999-4999-8999-999999999903', 3, 'मंदिर रोड व बस स्टँड', 'सकाळी ९:०० - ११:००', 'महेश', 'MH-14-GP-102', 'Pending')
ON CONFLICT (id) DO NOTHING;

INSERT INTO gram_sabha_meetings (id, title_en, title_mr, meeting_type, meeting_date, venue, agenda_items, resolutions_summary, attendance_count, is_past) VALUES
('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1', 'Gram Sabha — Works & Budget Review', 'विशेष ग्रामसभा — विकासकामे व निधी आढावा', 'Gram Sabha', NOW() + INTERVAL '7 days', 'ग्रामपंचायत कार्यालय, अवसरी खुर्द', ARRAY['विकासकामांचा आढावा', 'PM आवास व सौर पंप योजना नियोजन', 'वॉर्ड ४ पाणी टाकी दुरुस्ती'], '', 0, FALSE),
('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2', 'Past Gram Sabha — Monsoon Readiness', 'मागील ग्रामसभा — पावसाळा पूर्वतयारी', 'Gram Sabha', NOW() - INTERVAL '45 days', 'ग्रामपंचायत सभागृह', ARRAY['गटार स्वच्छता मोहीम', 'एलईडी पथदिवे बसवणे', 'ग्रामस्थ सूचना'], 'सर्व वॉर्डमध्ये एलईडी दिवे व गटार दुरुस्तीसाठी ₹८.५० लाख निधीस मंजुरी.', 142, TRUE)
ON CONFLICT (id) DO NOTHING;

INSERT INTO certificate_applications (id, application_no, applicant_name, applicant_phone, ward, certificate_type, submitted_doc_checklist, status, verified_by, issued_qr_token, remarks) VALUES
('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1', 'BC2026-046', 'रमेश विजय कुलकर्णी', '+91 9822334455', 2, 'Birth Certificate', ARRAY['Hospital Birth Slip', 'Parents ID Proof'], 'Approved', 'Suresh Patil (Sarpanch)', 'E491462E1C1A90F0', 'Verified & digitally signed PDF issued'),
('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2', 'RC2026-054', 'अनिता सुनील जाधव', '+91 9811122233', 3, 'Residence Certificate', ARRAY['Ration Card Copy', 'Light Bill'], 'Pending', '', '', 'Awaiting Gram Sevak review')
ON CONFLICT (application_no) DO NOTHING;

INSERT INTO document_sign_requests (id, request_no, citizen_name, citizen_phone, ward, document_title, signatory_role, citizen_notes, original_doc_name, status) VALUES
('cccccccc-cccc-4ccc-8ccc-ccccccccccc1', 'SIGN2026-001', 'संतोष काळे', '+91 9823445566', 4, 'शेतजमीन रस्ता ना-हरकत अर्ज (Farm Road NOC)', 'Sarpanch & Gram Sevak', 'कृपया सरपंच व ग्रामसेवक यांची डिजिटल स्वाक्षरी मिळावी.', 'farm_road_application.txt', 'Pending')
ON CONFLICT (request_no) DO NOTHING;

INSERT INTO tax_assessments (id, property_no, owner_name, owner_phone, ward, house_tax, water_tax, paid_amount, utr_ref, receipt_no, status, financial_year) VALUES
('dddddddd-dddd-4ddd-8ddd-ddddddddddd1', 'GP-H-101', 'अनिल शिवाजी पाटील', '+91 9876543210', 3, 480, 320, 0, '', '', 'Unpaid', '2026-27'),
('dddddddd-dddd-4ddd-8ddd-ddddddddddd2', 'GP-H-102', 'सुनिता रमेश पवार', '+91 9811223344', 4, 600, 350, 950, 'UPI629104821902', 'TAX2026-001', 'Paid', '2026-27'),
('dddddddd-dddd-4ddd-8ddd-ddddddddddd3', 'GP-H-103', 'संतोष तुकाराम काळे', '+91 9823445566', 4, 520, 300, 0, '', '', 'Unpaid', '2026-27'),
('dddddddd-dddd-4ddd-8ddd-ddddddddddd4', 'GP-H-104', 'प्रमोद निवृत्ती शिंदे', '+91 9855443322', 1, 450, 300, 0, '', '', 'Unpaid', '2026-27'),
('dddddddd-dddd-4ddd-8ddd-ddddddddddd5', 'GP-H-105', 'कविता प्रकाश मोरे', '+91 9766112233', 2, 700, 350, 1050, 'UPI629201948112', 'TAX2026-002', 'Paid', '2026-27')
ON CONFLICT (property_no) DO NOTHING;
