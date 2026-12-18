export type LangCode = 'mr' | 'en';

export type ComplaintCategory =
  | 'Road'
  | 'Water Supply'
  | 'Street Light'
  | 'Sanitation'
  | 'Drainage'
  | 'Environment'
  | 'Animal Control'
  | 'Other';

export type ComplaintStatus = 'Pending' | 'In Progress' | 'Resolved' | 'Rejected';

export type WorkStatus = 'Tendering' | 'In Progress' | 'Completed' | 'Delayed';

export type CertificateStatus = 'Pending' | 'Under Review' | 'Approved' | 'Rejected';

export interface VillageProfile {
  id: string;
  village_name_en: string;
  village_name_mr: string;
  taluka_en: string;
  taluka_mr: string;
  district_en: string;
  district_mr: string;
  helpline_phone: string;
  total_wards: number;
}

export interface ComplaintTimelineEntry {
  id: string;
  complaint_id: string;
  status: ComplaintStatus;
  stage_title_en: string;
  stage_title_mr: string;
  note: string;
  actor_name: string;
  created_at: string;
}

export interface Complaint {
  id: string;
  ticket_number: string;
  citizen_name: string;
  citizen_phone: string;
  citizen_preferred_lang: LangCode;
  ward: number;
  location_text: string;
  category: ComplaintCategory;
  title: string;
  title_mr: string;
  description: string;
  description_mr: string;
  photo_urls: string[];
  after_photo_urls?: string[];
  priority: 'Low' | 'Medium' | 'High' | 'Urgent';
  status: ComplaintStatus;
  assigned_department: string;
  sla_deadline: string;
  citizen_rating?: number | null;
  citizen_feedback?: string | null;
  citizen_verified?: boolean | null;
  created_at: string;
  updated_at: string;
  timeline?: ComplaintTimelineEntry[];
}

export interface WorkItem {
  id: string;
  work_code: string;
  title_en: string;
  title_mr: string;
  location_text: string;
  ward: number;
  department: string;
  contractor_name: string;
  estimated_cost: number;
  amount_spent: number;
  start_date: string;
  expected_end_date: string;
  progress_percent: number;
  status: WorkStatus;
  photo_urls: string[];
  verified_votes?: number;
  flagged_votes?: number;
}

export interface Scheme {
  id: string;
  name_en: string;
  name_mr: string;
  category: string;
  department: string;
  description_en: string;
  description_mr: string;
  eligibility_en: string;
  eligibility_mr: string;
  eligibility_tags: string[];
  benefit_amount_text: string;
  required_documents_en: string[];
  required_documents_mr: string[];
  application_url?: string;
  is_active: boolean;
  image_url?: string;
}

export interface Notice {
  id: string;
  title_en: string;
  title_mr: string;
  body_en: string;
  body_mr: string;
  category: string;
  target_audience: string;
  is_urgent: boolean;
  sent_at: string;
}

export interface UploadedCertificateDoc {
  name: string;
  data_url: string;
  status: 'Pending' | 'Verified' | 'Rejected';
}

export interface CertificateApplication {
  id: string;
  application_no: string;
  applicant_name: string;
  applicant_phone: string;
  ward: number;
  certificate_type: string;
  submitted_doc_checklist: string[];
  uploaded_docs?: UploadedCertificateDoc[];
  verified_by?: string;
  issued_pdf_data_url?: string;
  issued_qr_token?: string;
  status: CertificateStatus;
  remarks: string;
  applied_at: string;
}

export interface EmergencyService {
  id: string;
  name_en: string;
  name_mr: string;
  category: string;
  contact_number: string;
  secondary_number: string;
  address: string;
  ward: number;
  availability: string;
  notes: string;
  is_active: boolean;
}

export interface DocumentSignRequest {
  id: string;
  request_no: string;
  citizen_name: string;
  citizen_phone: string;
  ward: number;
  document_title: string;
  signatory_role: string;
  citizen_notes: string;
  original_doc_name: string;
  original_doc_data_url: string;
  status: 'Pending' | 'Signed' | 'Rejected';
  signed_doc_data_url: string;
  signed_by_name: string;
  official_remarks: string;
  signature_hash: string;
  created_at: string;
  updated_at: string;
}

export interface FinancialTransaction {
  id: string;
  tx_type: 'income' | 'expense';
  category: string;
  title: string;
  title_mr: string;
  amount: number;
  tx_date: string;
}

export interface WasteSchedule {
  id: string;
  ward: number;
  area_name: string;
  collection_time: string;
  assigned_worker: string;
  vehicle_number: string;
  status: 'Pending' | 'In Progress' | 'Completed';
}

export interface UtilityStatus {
  id: string;
  label_en: string;
  label_mr: string;
  status: 'Normal' | 'Maintenance' | 'Fault';
  detail_en: string;
  detail_mr: string;
  updated_at: string;
}

export interface GramSabhaMeeting {
  id: string;
  title_en: string;
  title_mr: string;
  meeting_type: string;
  meeting_date: string;
  venue: string;
  agenda_items: string[];
  resolutions_summary: string;
  attendance_count: number;
  is_past: boolean;
}

export interface CitizenProfile {
  full_name: string;
  phone: string;
  ward: number;
  sms_alerts_enabled: boolean;
}

export interface CitizenAccount {
  id: string;
  full_name: string;
  voter_id: string;
  phone: string;
  ward: number;
  photo_data_url?: string;
  approval_status: 'Pending' | 'Approved' | 'Rejected';
  rejection_reason?: string;
}

export interface TaxAssessment {
  id: string;
  property_no: string;
  owner_name: string;
  owner_phone: string;
  ward: number;
  house_tax: number;
  water_tax: number;
  paid_amount: number;
  utr_ref?: string;
  receipt_no?: string;
  receipt_pdf_data_url?: string;
  status: 'Unpaid' | 'Verification Pending' | 'Paid';
  financial_year: string;
  paid_at?: string;
}

export interface VerificationRecord {
  found: boolean;
  kind: string;
  ref_no: string;
  title: string;
  holder_name: string;
  ward: number;
  status: string;
  verified_by: string;
  hash_token: string;
  issued_at: string;
  village: string;
}

export type AppRoute =
  | 'home'
  | 'services'
  | 'complaints'
  | 'schemes'
  | 'profile'
  | 'works'
  | 'certificates'
  | 'emergency'
  | 'signing'
  | 'tax'
  | 'verify'
  | 'notices'
  | 'sabha'
  | 'waste';
