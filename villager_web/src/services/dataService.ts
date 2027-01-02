import type {
  CertificateApplication,
  CitizenAccount,
  CitizenProfile,
  Complaint,
  ComplaintCategory,
  DocumentSignRequest,
  EmergencyService,
  FinancialTransaction,
  GramSabhaMeeting,
  LangCode,
  Notice,
  Scheme,
  TaxAssessment,
  UploadedCertificateDoc,
  UtilityStatus,
  VerificationRecord,
  VillageProfile,
  WasteSchedule,
  WorkItem,
} from '../types/database';
import {
  SEED_CERTIFICATES,
  SEED_CITIZEN,
  SEED_COMPLAINTS,
  SEED_EMERGENCY_SERVICES,
  SEED_FINANCE,
  SEED_NOTICES,
  SEED_SABHA,
  SEED_SCHEMES,
  SEED_SIGN_REQUESTS,
  SEED_TAX_ASSESSMENTS,
  SEED_UTILITIES,
  SEED_VILLAGE,
  SEED_WASTE,
  SEED_WORKS,
} from './seedData';
import { hashPasswordPbkdf2, verifyPasswordPbkdf2 } from './cryptoCompat';
import { isSupabaseConfigured, supabase } from './supabaseClient';

const EXPLICIT_BRIDGE = import.meta.env.VITE_LOCAL_BRIDGE_URL?.trim() || '';
const GROQ_KEY = import.meta.env.VITE_GROQ_API_KEY?.trim() || '';
const IS_TEST = import.meta.env.MODE === 'test';
const PROFILE_STORAGE_KEY = 'mazi_gp_citizen_profile';
const ACCOUNT_STORAGE_KEY = 'mazi_gp_citizen_account';
const SNAPSHOT_CACHE_KEY = 'mazi_gp_snapshot_cache_v1';

export function getCachedVillageSnapshot(): VillageSnapshot | null {
  if (IS_TEST || typeof localStorage === 'undefined') return null;
  try {
    const raw = localStorage.getItem(SNAPSHOT_CACHE_KEY);
    return raw ? (JSON.parse(raw) as VillageSnapshot) : null;
  } catch {
    return null;
  }
}

export function saveCachedVillageSnapshot(snap: VillageSnapshot): void {
  if (IS_TEST || typeof localStorage === 'undefined') return;
  try {
    // Strip large inline data URLs before caching so localStorage stays tiny & fast
    const compact: VillageSnapshot = {
      ...snap,
      certificates: snap.certificates.map((c) => ({ ...c, issued_pdf_data_url: '', uploaded_docs: [] })),
      sign_requests: snap.sign_requests.map((s) => ({ ...s, original_doc_data_url: '', signed_doc_data_url: '' })),
      tax_assessments: (snap.tax_assessments || []).map((t) => ({ ...t, receipt_pdf_data_url: '' })),
    };
    localStorage.setItem(SNAPSHOT_CACHE_KEY, JSON.stringify(compact));
  } catch {
    // Ignore quota limits
  }
}

export function getBridgeBaseUrl(): string {
  if (EXPLICIT_BRIDGE) return EXPLICIT_BRIDGE.replace(/\/+$/, '');
  return 'http://127.0.0.1:8787';
}

/**
 * Only try the desktop Local Bridge when:
 * 1) VITE_LOCAL_BRIDGE_URL is explicitly configured, OR
 * 2) Running locally in desktop browser (localhost/127.0.0.1, not Capacitor native) without Supabase Cloud.
 * Deployed Web (Vercel/Netlify) & Android APK skip localhost immediately and talk directly to Supabase.
 */
export function isLocalBridgeEnabled(): boolean {
  if (IS_TEST) return false;
  if (EXPLICIT_BRIDGE) return true;
  if (isSupabaseConfigured) return false;
  if (typeof window === 'undefined') return false;
  const proto = window.location?.protocol || '';
  const host = window.location?.hostname || '';
  if (proto === 'capacitor:' || proto === 'file:') return false;
  return host === 'localhost' || host === '127.0.0.1';
}

const BRIDGE_BASE = getBridgeBaseUrl();

function newUuid(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (ch) => {
    const r = Math.floor(Math.random() * 16);
    const v = ch === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

// In-memory fallback store (used only if both Local Bridge and Supabase are unavailable)
let memoryComplaints: Complaint[] = [...SEED_COMPLAINTS];
let memoryWorks: WorkItem[] = [...SEED_WORKS];
let memoryCertificates: CertificateApplication[] = [...SEED_CERTIFICATES];
let memoryEmergency: EmergencyService[] = [...SEED_EMERGENCY_SERVICES];
let memorySignRequests: DocumentSignRequest[] = [...SEED_SIGN_REQUESTS];
let memoryTaxAssessments: TaxAssessment[] = [...SEED_TAX_ASSESSMENTS];
let memoryProfile: CitizenProfile = { ...SEED_CITIZEN };
let memoryCitizenAccounts: Array<CitizenAccount & { password: string }> = [
  {
    id: 'cit-demo-1',
    full_name: 'अनिल पाटील',
    voter_id: 'MH20260001',
    password: '1234',
    phone: '+91 9876543210',
    ward: 3,
    photo_data_url: '',
    approval_status: 'Approved',
  },
];

export interface VillageSnapshot {
  village: VillageProfile;
  complaints: Complaint[];
  works: WorkItem[];
  schemes: Scheme[];
  notices: Notice[];
  certificates: CertificateApplication[];
  finance: FinancialTransaction[];
  waste: WasteSchedule[];
  sabha: GramSabhaMeeting[];
  utilities: UtilityStatus[];
  emergency_services: EmergencyService[];
  sign_requests: DocumentSignRequest[];
  tax_assessments?: TaxAssessment[];
  office_upi_id?: string;
  connectionMode: 'supabase' | 'local_bridge' | 'offline_memory';
}

export interface AITriageResult {
  category: ComplaintCategory;
  assigned_department: string;
  priority: 'Low' | 'Medium' | 'High' | 'Urgent';
  suggested_sla_days: number;
  english_summary: string;
  marathi_summary: string;
  ai_reasoning: string;
  detected_ward: number;
}

async function fetchBridgeJson<T>(path: string, init?: RequestInit): Promise<T> {
  if (!isLocalBridgeEnabled()) {
    throw new Error('Local bridge disabled in cloud/mobile runtime');
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 1800);
  try {
    const res = await fetch(`${BRIDGE_BASE}${path}`, { ...init, signal: controller.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export async function loadVillageSnapshot(): Promise<VillageSnapshot> {
  // 1. Supabase Cloud (Production Web, Android APK & Desktop Sync)
  if (isSupabaseConfigured && supabase) {
    try {
      const [
        vRes,
        cRes,
        tlRes,
        wRes,
        sRes,
        nRes,
        fRes,
        wsRes,
        sbRes,
        certRes,
        emgRes,
        sigRes,
        taxRes,
        utRes,
        cfgRes,
      ] = await Promise.all([
        supabase.from('village_profile').select('*').limit(1).maybeSingle(),
        supabase
          .from('complaints')
          .select(
            'id,ticket_number,citizen_id,citizen_name,citizen_phone,citizen_preferred_lang,ward,location_text,latitude,longitude,category,title,title_mr,description,description_mr,photo_urls,after_photo_urls,citizen_verified,priority,status,assigned_department,assigned_staff_id,sla_deadline,resolved_at,resolution_notes,citizen_rating,citizen_feedback,ai_summary_en,ai_summary_mr,ai_reasoning,is_ai_triaged,source_channel,created_at,updated_at'
          )
          .order('created_at', { ascending: false }),
        supabase.from('complaint_timeline').select('*').order('created_at', { ascending: true }),
        supabase.from('works').select('*').order('updated_at', { ascending: false }),
        supabase
          .from('schemes')
          .select(
            'id,name_en,name_mr,category,department,description_en,description_mr,eligibility_en,eligibility_mr,eligibility_tags,benefit_amount_text,required_documents_en,required_documents_mr,application_url,applications_count,is_active,created_at,updated_at'
          )
          .eq('is_active', true)
          .order('updated_at', { ascending: false }),
        supabase
          .from('notices')
          .select(
            'id,title_en,title_mr,body_en,body_mr,sms_text_mr,sms_text_en,category,target_audience,channel,status,is_urgent,scheduled_at,sent_at,created_at,updated_at'
          )
          .eq('status', 'Sent')
          .order('created_at', { ascending: false }),
        supabase.from('financial_transactions').select('*').order('tx_date', { ascending: false }),
        supabase.from('waste_schedules').select('*').order('ward', { ascending: true }),
        supabase.from('gram_sabha_meetings').select('*').order('meeting_date', { ascending: false }),
        supabase.from('certificate_applications').select('*').order('applied_at', { ascending: false }),
        supabase.from('emergency_services').select('*').eq('is_active', true).order('category', { ascending: true }),
        supabase.from('document_sign_requests').select('*').order('created_at', { ascending: false }),
        supabase.from('tax_assessments').select('*').order('property_no', { ascending: true }),
        supabase.from('utility_status').select('*').order('id', { ascending: true }),
        supabase.from('app_config').select('key,value'),
      ]);

      const timelines = tlRes.data || [];
      const complaints: Complaint[] = (cRes.data || []).map((c: Record<string, unknown>) => ({
        ...(c as unknown as Complaint),
        title_mr: (c.title_mr as string) || (c.title as string),
        description_mr: (c.description_mr as string) || (c.description as string),
        photo_urls: (c.photo_urls as string[]) || [],
        after_photo_urls: (c.after_photo_urls as string[]) || [],
        timeline: timelines.filter((t: Record<string, unknown>) => t.complaint_id === c.id),
      }));

      const cfgMap = new Map<string, string>(
        ((cfgRes.data as Array<{ key: string; value: string }>) || []).map((r) => [r.key, r.value])
      );

      const certs = ((certRes.data as CertificateApplication[]) || []).map((c) => ({
        ...c,
        submitted_doc_checklist: c.submitted_doc_checklist || [],
        uploaded_docs: c.uploaded_docs || [],
      }));

      const validVillage = !vRes.error && vRes.data ? (vRes.data as VillageProfile) : SEED_VILLAGE;
      const validWorks = !wRes.error ? ((wRes.data as WorkItem[]) || []) : memoryWorks;
      const validSchemes = !sRes.error ? ((sRes.data as Scheme[]) || []) : SEED_SCHEMES;
      const validNotices = !nRes.error ? ((nRes.data as Notice[]) || []) : SEED_NOTICES;
      const validFinance = !fRes.error ? ((fRes.data as FinancialTransaction[]) || []) : SEED_FINANCE;
      const validWaste = !wsRes.error ? ((wsRes.data as WasteSchedule[]) || []) : SEED_WASTE;
      const validSabha = !sbRes.error ? ((sbRes.data as GramSabhaMeeting[]) || []) : SEED_SABHA;
      const validUtilities = !utRes.error ? ((utRes.data as UtilityStatus[]) || []) : SEED_UTILITIES;
      const validEmergency = !emgRes.error ? ((emgRes.data as EmergencyService[]) || []) : memoryEmergency;
      const validSignRequests = !sigRes.error ? ((sigRes.data as DocumentSignRequest[]) || []) : memorySignRequests;
      const validTax = !taxRes.error ? ((taxRes.data as TaxAssessment[]) || []) : memoryTaxAssessments;
      const validComplaints = !cRes.error ? complaints : memoryComplaints;
      const validCerts = !certRes.error ? certs : memoryCertificates;

      if (!cRes.error) memoryComplaints = validComplaints;
      if (!wRes.error) memoryWorks = validWorks;
      if (!certRes.error) memoryCertificates = validCerts;
      if (!emgRes.error) memoryEmergency = validEmergency;
      if (!sigRes.error) memorySignRequests = validSignRequests;
      if (!taxRes.error) memoryTaxAssessments = validTax;

      const snap: VillageSnapshot = {
        village: validVillage,
        complaints: validComplaints,
        works: validWorks,
        schemes: validSchemes,
        notices: validNotices,
        certificates: validCerts,
        finance: validFinance,
        waste: validWaste,
        sabha: validSabha,
        utilities: validUtilities,
        emergency_services: validEmergency,
        sign_requests: validSignRequests,
        tax_assessments: validTax,
        office_upi_id: cfgMap.get('office_upi_id') || 'grampanchayat.awasari@sbi',
        connectionMode: 'supabase',
      };
      saveCachedVillageSnapshot(snap);
      return snap;
    } catch {
      // Fall through to Local Bridge or Offline fallback
    }
  }

  // 2. Local SQLite Bridge (live two-way sync with Admin Desktop Software)
  try {
    const data = await fetchBridgeJson<Omit<VillageSnapshot, 'connectionMode'>>('/api/snapshot');
    memoryComplaints = data.complaints;
    memoryWorks = data.works;
    memoryCertificates = data.certificates;
    if (data.emergency_services) memoryEmergency = data.emergency_services;
    if (data.sign_requests) memorySignRequests = data.sign_requests;
    if (data.tax_assessments) memoryTaxAssessments = data.tax_assessments;
    return {
      ...data,
      utilities: data.utilities?.length ? data.utilities : SEED_UTILITIES,
      emergency_services: data.emergency_services || SEED_EMERGENCY_SERVICES,
      sign_requests: data.sign_requests || SEED_SIGN_REQUESTS,
      tax_assessments: data.tax_assessments || SEED_TAX_ASSESSMENTS,
      office_upi_id: data.office_upi_id || 'grampanchayat.awasari@sbi',
      connectionMode: 'local_bridge',
    };
  } catch {
    // 3. In-memory fallback (unit tests or standalone preview)
    return {
      village: SEED_VILLAGE,
      complaints: memoryComplaints,
      works: memoryWorks,
      schemes: SEED_SCHEMES,
      notices: SEED_NOTICES,
      certificates: memoryCertificates,
      finance: SEED_FINANCE,
      waste: SEED_WASTE,
      sabha: SEED_SABHA,
      utilities: SEED_UTILITIES,
      emergency_services: memoryEmergency,
      sign_requests: memorySignRequests,
      tax_assessments: memoryTaxAssessments,
      office_upi_id: 'grampanchayat.awasari@sbi',
      connectionMode: 'offline_memory',
    };
  }
}

export async function createCitizenComplaint(input: {
  citizen_name: string;
  citizen_phone: string;
  ward: number;
  location_text: string;
  category: ComplaintCategory;
  title: string;
  description: string;
  photoDataUrl?: string;
  lang: LangCode;
}): Promise<Complaint> {
  // Try Local SQLite Bridge first so Admin Desktop receives it immediately
  try {
    const created = await fetchBridgeJson<Complaint>('/api/complaints', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        citizen_name: input.citizen_name,
        citizen_phone: input.citizen_phone,
        ward: input.ward,
        location_text: input.location_text || `वॉर्ड ${input.ward}`,
        category: input.category,
        title: input.title,
        description: input.description,
        photo_urls: input.photoDataUrl ? [input.photoDataUrl] : [],
        lang: input.lang,
      }),
    });
    memoryComplaints = [created, ...memoryComplaints];
    return created;
  } catch {
    // Fallback to in-memory or Supabase
  }

  const seq = 488 + memoryComplaints.length;
  const now = new Date().toISOString();
  const sla = new Date(Date.now() + 3 * 86400000).toISOString();
  const id = newUuid();

  const deptMap: Record<ComplaintCategory, string> = {
    'Water Supply': 'Water Dept.',
    'Street Light': 'Electricity Dept.',
    Road: 'Road Dept.',
    Sanitation: 'Sanitation Worker',
    Drainage: 'Gram Sevak',
    Environment: 'Forestry Dept.',
    'Animal Control': 'Animal Control',
    Other: 'Gram Sevak',
  };

  const timelineItem = {
    id: newUuid(),
    complaint_id: id,
    status: 'Pending' as const,
    stage_title_en: 'Complaint Registered',
    stage_title_mr: 'तक्रार नोंदवली',
    note: 'नागरिक पोर्टल / मोबाईल ॲपद्वारे तक्रार नोंदवली.',
    actor_name: input.citizen_name,
    created_at: now,
  };

  const newComplaint: Complaint = {
    id,
    ticket_number: `#GP${new Date().getFullYear()}-${seq}`,
    citizen_name: input.citizen_name,
    citizen_phone: input.citizen_phone,
    citizen_preferred_lang: input.lang,
    ward: input.ward,
    location_text: input.location_text || `वॉर्ड ${input.ward}`,
    category: input.category,
    title: input.title,
    title_mr: input.title,
    description: input.description,
    description_mr: input.description,
    photo_urls: input.photoDataUrl ? [input.photoDataUrl] : [],
    priority: input.category === 'Water Supply' ? 'Urgent' : 'Medium',
    status: 'Pending',
    assigned_department: deptMap[input.category],
    sla_deadline: sla,
    created_at: now,
    updated_at: now,
    timeline: [timelineItem],
  };

  if (isSupabaseConfigured && supabase) {
    try {
      const { timeline: _tl, ...dbRow } = newComplaint;
      void _tl;
      const { error: cErr } = await supabase.from('complaints').insert({
        ...dbRow,
        source_channel: typeof window !== 'undefined' && window.location?.protocol === 'capacitor:' ? 'android' : 'web',
      });
      if (cErr) console.warn('Supabase complaint insert error:', cErr.message);
      const { error: tlErr } = await supabase.from('complaint_timeline').insert(timelineItem);
      if (tlErr) console.warn('Supabase timeline insert error:', tlErr.message);
    } catch {
      // Keep local fallback copy
    }
  }

  memoryComplaints = [newComplaint, ...memoryComplaints];
  return newComplaint;
}

export async function saveComplaintFeedback(
  complaintId: string,
  rating: number,
  feedback: string
): Promise<Complaint[]> {
  try {
    await fetchBridgeJson(`/api/complaints/${complaintId}/feedback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rating, feedback }),
    });
  } catch {
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase
        .from('complaints')
        .update({ citizen_rating: rating, citizen_feedback: feedback, updated_at: new Date().toISOString() })
        .eq('id', complaintId);
      if (error) console.warn('Supabase feedback error:', error.message);
    }
  }
  memoryComplaints = memoryComplaints.map((c) =>
    c.id === complaintId ? { ...c, citizen_rating: rating, citizen_feedback: feedback } : c
  );
  return memoryComplaints;
}

export async function createCertificateRequest(input: {
  applicant_name: string;
  applicant_phone: string;
  ward: number;
  certificate_type: string;
  docs: string[];
  uploaded_docs?: UploadedCertificateDoc[];
}): Promise<CertificateApplication> {
  try {
    const created = await fetchBridgeJson<CertificateApplication>('/api/certificates', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    });
    memoryCertificates = [created, ...memoryCertificates];
    return created;
  } catch {
    const item: CertificateApplication = {
      id: newUuid(),
      application_no: `CERT${new Date().getFullYear()}-${124 + memoryCertificates.length}`,
      applicant_name: input.applicant_name,
      applicant_phone: input.applicant_phone,
      ward: input.ward,
      certificate_type: input.certificate_type,
      submitted_doc_checklist: input.docs,
      uploaded_docs: input.uploaded_docs || [],
      status: 'Pending',
      remarks: 'ऑनलाइन अर्ज प्राप्त — तपासणी प्रलंबित',
      applied_at: new Date().toISOString(),
    };
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase.from('certificate_applications').insert({
        id: item.id,
        application_no: item.application_no,
        applicant_name: item.applicant_name,
        applicant_phone: item.applicant_phone,
        ward: item.ward,
        certificate_type: item.certificate_type,
        submitted_doc_checklist: item.submitted_doc_checklist,
        uploaded_docs: item.uploaded_docs || [],
        status: item.status,
        remarks: item.remarks,
        applied_at: item.applied_at,
        updated_at: item.applied_at,
      });
      if (error) console.warn('Supabase certificate insert error:', error.message);
    }
    memoryCertificates = [item, ...memoryCertificates];
    return item;
  }
}

export async function createSignRequest(input: {
  citizen_name: string;
  citizen_phone: string;
  ward: number;
  document_title: string;
  signatory_role: string;
  citizen_notes: string;
  original_doc_name: string;
  original_doc_data_url: string;
}): Promise<DocumentSignRequest> {
  try {
    const created = await fetchBridgeJson<DocumentSignRequest>('/api/sign-requests', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    });
    memorySignRequests = [created, ...memorySignRequests];
    return created;
  } catch {
    const now = new Date().toISOString();
    const item: DocumentSignRequest = {
      id: newUuid(),
      request_no: `SIGN${new Date().getFullYear()}-${String(memorySignRequests.length + 1).padStart(3, '0')}`,
      citizen_name: input.citizen_name,
      citizen_phone: input.citizen_phone,
      ward: input.ward,
      document_title: input.document_title,
      signatory_role: input.signatory_role,
      citizen_notes: input.citizen_notes,
      original_doc_name: input.original_doc_name,
      original_doc_data_url: input.original_doc_data_url,
      status: 'Pending',
      signed_doc_data_url: '',
      signed_by_name: '',
      official_remarks: '',
      signature_hash: '',
      created_at: now,
      updated_at: now,
    };
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase.from('document_sign_requests').insert(item);
      if (error) console.warn('Supabase sign request insert error:', error.message);
    }
    memorySignRequests = [item, ...memorySignRequests];
    return item;
  }
}

export function getCitizenProfile(): CitizenProfile {
  if (!IS_TEST && typeof localStorage !== 'undefined') {
    try {
      const raw = localStorage.getItem(PROFILE_STORAGE_KEY);
      if (raw) {
        return { ...memoryProfile, ...(JSON.parse(raw) as Partial<CitizenProfile>) };
      }
    } catch {
      // Ignore storage error
    }
  }
  return memoryProfile;
}

export function saveCitizenProfile(profile: CitizenProfile): void {
  memoryProfile = { ...profile };
  if (!IS_TEST && typeof localStorage !== 'undefined') {
    try {
      localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(memoryProfile));
    } catch {
      // Ignore storage error
    }
  }
}

export function getSavedCitizenAccount(): CitizenAccount | null {
  if (IS_TEST || typeof localStorage === 'undefined') return null;
  try {
    const raw = localStorage.getItem(ACCOUNT_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as CitizenAccount) : null;
  } catch {
    return null;
  }
}

export function saveCitizenAccount(account: CitizenAccount | null): void {
  if (IS_TEST || typeof localStorage === 'undefined') return;
  try {
    if (account) {
      localStorage.setItem(ACCOUNT_STORAGE_KEY, JSON.stringify(account));
    } else {
      localStorage.removeItem(ACCOUNT_STORAGE_KEY);
    }
  } catch {
    // Ignore storage error
  }
}

export async function triageVoiceComplaint(text: string): Promise<AITriageResult> {
  try {
    return await fetchBridgeJson<AITriageResult>('/api/ai/triage', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    });
  } catch {
    const low = text.toLowerCase();
    let category: ComplaintCategory = 'Other';
    let assigned_department = 'Gram Sevak';
    if (/(water|pipe|पाणी|नळ|जलवाहिनी|टँकर)/.test(low)) {
      category = 'Water Supply';
      assigned_department = 'Water Dept.';
    } else if (/(light|bulb|lamp|दिवा|पथदिवे|वीज)/.test(low)) {
      category = 'Street Light';
      assigned_department = 'Electricity Dept.';
    } else if (/(road|pothole|रस्ता|खड्डा|डांबरी)/.test(low)) {
      category = 'Road';
      assigned_department = 'Road Dept.';
    } else if (/(garbage|waste|clean|कचरा|स्वच्छता|गटार)/.test(low)) {
      category = 'Sanitation';
      assigned_department = 'Sanitation Worker';
    }
    const wardMatch = text.match(/(?:ward|वॉर्ड|प्रभाग)\s*(\d+)/i);
    return {
      category,
      assigned_department,
      priority: category === 'Water Supply' ? 'Urgent' : 'High',
      suggested_sla_days: 3,
      english_summary: text.slice(0, 72),
      marathi_summary: text.slice(0, 72),
      ai_reasoning: 'Offline voice keyword routing',
      detected_ward: wardMatch ? Number(wardMatch[1]) : memoryProfile.ward || 1,
    };
  }
}

export async function verifyComplaintResolution(
  complaintId: string,
  confirmed: boolean,
  note?: string
): Promise<Complaint[]> {
  try {
    const updated = await fetchBridgeJson<Complaint>(`/api/complaints/${complaintId}/verify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirmed, note: note || '' }),
    });
    memoryComplaints = memoryComplaints.map((c) => (c.id === complaintId ? updated : c));
    return memoryComplaints;
  } catch {
    const nextStatus = confirmed ? 'Resolved' : 'Pending';
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase
        .from('complaints')
        .update({
          status: nextStatus,
          citizen_verified: confirmed,
          resolution_notes: note || '',
          updated_at: new Date().toISOString(),
        })
        .eq('id', complaintId);
      if (error) console.warn('Supabase verify resolution error:', error.message);
    }
    memoryComplaints = memoryComplaints.map((c) =>
      c.id === complaintId
        ? {
            ...c,
            status: nextStatus,
            citizen_verified: confirmed,
            updated_at: new Date().toISOString(),
          }
        : c
    );
    return memoryComplaints;
  }
}

export async function auditWorkQuality(workId: string, verified: boolean): Promise<WorkItem[]> {
  try {
    const updated = await fetchBridgeJson<WorkItem>(`/api/works/${workId}/audit`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ verified }),
    });
    memoryWorks = memoryWorks.map((w) => (w.id === workId ? updated : w));
    return memoryWorks;
  } catch {
    if (isSupabaseConfigured && supabase) {
      const { data: current } = await supabase
        .from('works')
        .select('verified_votes,flagged_votes')
        .eq('id', workId)
        .maybeSingle();
      if (current) {
        const patch = verified
          ? { verified_votes: Number(current.verified_votes || 0) + 1, updated_at: new Date().toISOString() }
          : { flagged_votes: Number(current.flagged_votes || 0) + 1, updated_at: new Date().toISOString() };
        const { error } = await supabase.from('works').update(patch).eq('id', workId);
        if (error) console.warn('Supabase work audit error:', error.message);
      }
    }
    memoryWorks = memoryWorks.map((w) => {
      if (w.id !== workId) return w;
      return {
        ...w,
        verified_votes: (w.verified_votes || 0) + (verified ? 1 : 0),
        flagged_votes: (w.flagged_votes || 0) + (verified ? 0 : 1),
      };
    });
    return memoryWorks;
  }
}

export interface CitizenAuthResult {
  status: 'Pending' | 'Approved' | 'Rejected';
  user: CitizenAccount;
}

export async function loginCitizenAccount(identifier: string, password: string): Promise<CitizenAuthResult> {
  if (isSupabaseConfigured && supabase) {
    const cleanIdent = identifier.trim();
    const { data: rows, error } = await supabase
      .from('citizen_accounts')
      .select('*')
      .or(`voter_id.ilike.${cleanIdent},full_name.ilike.${cleanIdent}`)
      .limit(1);
    if (!error) {
      const match = (rows || [])[0] as (CitizenAccount & { password_hash: string }) | undefined;
      if (!match) {
        throw new Error('Account not found. Please register first.');
      }
      const valid = await verifyPasswordPbkdf2(password, match.password_hash);
      if (!valid) {
        throw new Error('Incorrect password.');
      }
      const { password_hash: _ph, ...safeUser } = match;
      void _ph;
      return { status: safeUser.approval_status, user: safeUser };
    }
  }

  if (isLocalBridgeEnabled()) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2200);
    try {
      const res = await fetch(`${BRIDGE_BASE}/api/citizens/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ identifier, password }),
        signal: controller.signal,
      });
      if (!res.ok) {
        const errBody = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(errBody.detail || `HTTP ${res.status}`);
      }
      return (await res.json()) as CitizenAuthResult;
    } catch (err) {
      if (err instanceof Error && (err.message.includes('not found') || err.message.includes('password'))) {
        throw err;
      }
    } finally {
      clearTimeout(timer);
    }
  }

  const clean = identifier.trim().toLowerCase();
  const match = memoryCitizenAccounts.find(
    (c) => c.voter_id.toLowerCase() === clean || c.full_name.toLowerCase() === clean
  );
  if (!match) {
    throw new Error('Account not found. Please register first.');
  }
  if (match.password !== password) {
    throw new Error('Incorrect password.');
  }
  const { password: _pw, ...safeUser } = match;
  void _pw;
  return { status: safeUser.approval_status, user: safeUser };
}

export async function registerCitizenAccount(input: {
  full_name: string;
  voter_id: string;
  password: string;
  phone?: string;
  ward?: number;
  photo_data_url?: string;
}): Promise<CitizenAuthResult> {
  const cleanVid = input.voter_id.trim().toUpperCase();

  if (isSupabaseConfigured && supabase) {
    const { data: existing } = await supabase
      .from('citizen_accounts')
      .select('id')
      .ilike('voter_id', cleanVid)
      .maybeSingle();
    if (existing) {
      throw new Error('Voter ID is already registered.');
    }
    const id = newUuid();
    const password_hash = await hashPasswordPbkdf2(input.password);
    const payload = {
      id,
      full_name: input.full_name.trim(),
      voter_id: cleanVid,
      password_hash,
      phone: input.phone || '',
      ward: input.ward || 1,
      photo_data_url: input.photo_data_url || '',
      approval_status: 'Pending' as const,
    };
    const { error } = await supabase.from('citizen_accounts').insert(payload);
    if (error) {
      throw new Error(error.message || 'Registration failed.');
    }
    const { password_hash: _ph, ...safeUser } = payload;
    void _ph;
    return { status: 'Pending', user: safeUser };
  }

  if (isLocalBridgeEnabled()) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2500);
    try {
      const res = await fetch(`${BRIDGE_BASE}/api/citizens/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(input),
        signal: controller.signal,
      });
      if (!res.ok) {
        const errBody = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(errBody.detail || `HTTP ${res.status}`);
      }
      return (await res.json()) as CitizenAuthResult;
    } catch (err) {
      if (err instanceof Error && err.message.includes('already registered')) {
        throw err;
      }
    } finally {
      clearTimeout(timer);
    }
  }

  if (memoryCitizenAccounts.some((c) => c.voter_id.toUpperCase() === cleanVid)) {
    throw new Error('Voter ID is already registered.');
  }
  const created: CitizenAccount & { password: string } = {
    id: `cit-${Date.now()}`,
    full_name: input.full_name.trim(),
    voter_id: cleanVid,
    password: input.password,
    phone: input.phone || '',
    ward: input.ward || 1,
    photo_data_url: input.photo_data_url || '',
    approval_status: 'Pending',
  };
  memoryCitizenAccounts = [created, ...memoryCitizenAccounts];
  const { password: _pw, ...safeUser } = created;
  void _pw;
  return { status: 'Pending', user: safeUser };
}

export async function checkCitizenApprovalStatus(voterId: string): Promise<CitizenAuthResult | null> {
  if (isSupabaseConfigured && supabase) {
    const { data: row } = await supabase
      .from('citizen_accounts')
      .select('id,full_name,voter_id,phone,ward,photo_data_url,approval_status,rejection_reason')
      .ilike('voter_id', voterId.trim())
      .maybeSingle();
    if (row) {
      const user = row as CitizenAccount;
      return { status: user.approval_status, user };
    }
  }
  try {
    return await fetchBridgeJson<CitizenAuthResult>(`/api/citizens/status/${encodeURIComponent(voterId)}`);
  } catch {
    const match = memoryCitizenAccounts.find((c) => c.voter_id.toUpperCase() === voterId.trim().toUpperCase());
    if (!match) return null;
    const { password: _pw, ...safeUser } = match;
    void _pw;
    return { status: safeUser.approval_status, user: safeUser };
  }
}

export async function transcribeVoiceAudio(
  audioBase64: string,
  mimeType: string,
  lang: LangCode
): Promise<{ text: string; model: string }> {
  if (isLocalBridgeEnabled()) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    try {
      const res = await fetch(`${BRIDGE_BASE}/api/ai/transcribe`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ audio_b64: audioBase64, mime_type: mimeType, lang }),
        signal: controller.signal,
      });
      if (res.ok) {
        return (await res.json()) as { text: string; model: string };
      }
    } catch {
      // Fall through to direct Groq Whisper if VITE_GROQ_API_KEY is configured
    } finally {
      clearTimeout(timer);
    }
  }

  if (GROQ_KEY && !IS_TEST) {
    const cleanB64 = audioBase64.includes(',') ? audioBase64.split(',', 2)[1] : audioBase64;
    const bin = atob(cleanB64);
    const arr = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) arr[i] = bin.charCodeAt(i);
    const ext = mimeType.includes('wav') ? 'wav' : mimeType.includes('mp4') ? 'm4a' : 'webm';
    const blob = new Blob([arr], { type: mimeType || 'audio/webm' });
    const form = new FormData();
    form.append('file', blob, `voice.${ext}`);
    form.append('model', 'whisper-large-v3-turbo');
    form.append('language', lang === 'mr' ? 'mr' : 'en');
    form.append('response_format', 'json');
    const resp = await fetch('https://api.groq.com/openai/v1/audio/transcriptions', {
      method: 'POST',
      headers: { Authorization: `Bearer ${GROQ_KEY}` },
      body: form,
    });
    if (!resp.ok) {
      throw new Error(`Whisper HTTP ${resp.status}`);
    }
    const data = (await resp.json()) as { text?: string };
    return { text: (data.text || '').trim(), model: 'whisper-large-v3-turbo' };
  }

  throw new Error('Speech transcription requires Local Bridge or VITE_GROQ_API_KEY.');
}

export async function verifyDocumentToken(rawToken: string): Promise<VerificationRecord | null> {
  const token = rawToken.trim();
  if (!token) return null;

  if (isSupabaseConfigured && supabase) {
    try {
      const clean = token.includes('#verify=') ? token.split('#verify=')[1].trim() : token;
      const [{ data: certs }, { data: sigs }, { data: taxes }, { data: vil }] = await Promise.all([
        supabase
          .from('certificate_applications')
          .select('application_no,certificate_type,applicant_name,ward,status,verified_by,issued_qr_token,applied_at,updated_at')
          .or(`application_no.ilike.${clean},issued_qr_token.ilike.${clean}`)
          .limit(1),
        supabase
          .from('document_sign_requests')
          .select('request_no,document_title,citizen_name,ward,status,signed_by_name,signatory_role,signature_hash,updated_at')
          .or(`request_no.ilike.${clean},signature_hash.ilike.${clean}`)
          .limit(1),
        supabase
          .from('tax_assessments')
          .select('receipt_no,property_no,owner_name,ward,status,financial_year,paid_at,updated_at')
          .or(`receipt_no.ilike.${clean},property_no.ilike.${clean}`)
          .limit(1),
        supabase.from('village_profile').select('village_name_en').limit(1).maybeSingle(),
      ]);
      const gpName = (vil as { village_name_en?: string } | null)?.village_name_en || SEED_VILLAGE.village_name_en;
      if (certs && certs.length) {
        const c = certs[0] as Record<string, unknown>;
        return {
          found: true,
          kind: 'Official Digital Certificate',
          ref_no: String(c.application_no),
          title: String(c.certificate_type),
          holder_name: String(c.applicant_name),
          ward: Number(c.ward || 1),
          status: String(c.status),
          verified_by: String(c.verified_by || 'Grampanchayat Authority'),
          hash_token: String(c.issued_qr_token || c.application_no),
          issued_at: String(c.updated_at || c.applied_at),
          village: gpName,
        };
      }
      if (sigs && sigs.length) {
        const s = sigs[0] as Record<string, unknown>;
        return {
          found: true,
          kind: 'Digitally Signed Document (E-Sign)',
          ref_no: String(s.request_no),
          title: String(s.document_title),
          holder_name: String(s.citizen_name),
          ward: Number(s.ward || 1),
          status: String(s.status),
          verified_by: String(s.signed_by_name || s.signatory_role),
          hash_token: String(s.signature_hash || s.request_no),
          issued_at: String(s.updated_at),
          village: gpName,
        };
      }
      if (taxes && taxes.length) {
        const t = taxes[0] as Record<string, unknown>;
        return {
          found: true,
          kind: 'House & Water Tax Receipt',
          ref_no: String(t.receipt_no || t.property_no),
          title: `Property ${t.property_no} (${t.financial_year})`,
          holder_name: String(t.owner_name),
          ward: Number(t.ward || 1),
          status: String(t.status),
          verified_by: 'Gram Sevak / Clerk',
          hash_token: String(t.receipt_no || t.property_no),
          issued_at: String(t.paid_at || t.updated_at),
          village: gpName,
        };
      }
      return null;
    } catch {
      // Fallback below
    }
  }

  try {
    return await fetchBridgeJson<VerificationRecord>(`/api/verify/${encodeURIComponent(token)}`);
  } catch {
    const norm = token.toUpperCase();
    const cert = memoryCertificates.find(
      (c) =>
        c.application_no.toUpperCase() === norm ||
        (c.issued_qr_token || '').toUpperCase().includes(norm)
    );
    if (cert) {
      return {
        found: true,
        kind: 'Official Digital Certificate',
        ref_no: cert.application_no,
        title: cert.certificate_type,
        holder_name: cert.applicant_name,
        ward: cert.ward,
        status: cert.status,
        verified_by: cert.verified_by || 'Grampanchayat Authority',
        hash_token: cert.issued_qr_token || cert.application_no,
        issued_at: cert.applied_at,
        village: SEED_VILLAGE.village_name_en,
      };
    }
    const sig = memorySignRequests.find(
      (s) =>
        s.request_no.toUpperCase() === norm ||
        (s.signature_hash || '').toUpperCase().includes(norm)
    );
    if (sig) {
      return {
        found: true,
        kind: 'Digitally Signed Document (E-Sign)',
        ref_no: sig.request_no,
        title: sig.document_title,
        holder_name: sig.citizen_name,
        ward: sig.ward,
        status: sig.status,
        verified_by: sig.signed_by_name || sig.signatory_role,
        hash_token: sig.signature_hash || sig.request_no,
        issued_at: sig.updated_at,
        village: SEED_VILLAGE.village_name_en,
      };
    }
    const tax = memoryTaxAssessments.find(
      (t) =>
        (t.receipt_no || '').toUpperCase() === norm ||
        t.property_no.toUpperCase() === norm
    );
    if (tax) {
      return {
        found: true,
        kind: 'House & Water Tax Receipt',
        ref_no: tax.receipt_no || tax.property_no,
        title: `Property ${tax.property_no} (${tax.financial_year})`,
        holder_name: tax.owner_name,
        ward: tax.ward,
        status: tax.status,
        verified_by: 'Gram Sevak / Clerk',
        hash_token: tax.receipt_no || tax.property_no,
        issued_at: tax.paid_at || '2026-10-08',
        village: SEED_VILLAGE.village_name_en,
      };
    }
    return null;
  }
}

export async function submitTaxUpiPayment(
  taxId: string,
  paidAmount: number,
  utrRef: string
): Promise<TaxAssessment> {
  if (isSupabaseConfigured && supabase) {
    const cleanUtr = utrRef.trim().toUpperCase();
    const { data: updated, error } = await supabase
      .from('tax_assessments')
      .update({
        paid_amount: paidAmount,
        utr_ref: cleanUtr,
        status: 'Verification Pending',
        updated_at: new Date().toISOString(),
      })
      .eq('id', taxId)
      .select('*')
      .maybeSingle();
    if (!error && updated) {
      const row = updated as TaxAssessment;
      memoryTaxAssessments = memoryTaxAssessments.map((t) => (t.id === row.id ? row : t));
      return row;
    }
  }
  try {
    const updated = await fetchBridgeJson<TaxAssessment>(`/api/tax/${encodeURIComponent(taxId)}/submit-upi`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paid_amount: paidAmount, utr_ref: utrRef }),
    });
    memoryTaxAssessments = memoryTaxAssessments.map((t) => (t.id === updated.id ? updated : t));
    return updated;
  } catch {
    let matched: TaxAssessment | undefined;
    memoryTaxAssessments = memoryTaxAssessments.map((t) => {
      if (t.id !== taxId) return t;
      matched = {
        ...t,
        paid_amount: paidAmount,
        utr_ref: utrRef.trim(),
        status: 'Verification Pending',
      };
      return matched;
    });
    if (!matched) {
      throw new Error('Tax assessment not found');
    }
    return matched;
  }
}
