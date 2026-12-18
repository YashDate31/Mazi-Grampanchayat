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
import { isSupabaseConfigured, supabase } from './supabaseClient';

const BRIDGE_BASE = import.meta.env.VITE_LOCAL_BRIDGE_URL?.trim() || 'http://127.0.0.1:8787';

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
  // 1. Supabase Cloud (when credentials configured later)
  if (isSupabaseConfigured && supabase) {
    try {
      const [vRes, cRes, tlRes, wRes, sRes, nRes, fRes, wsRes, sbRes] = await Promise.all([
        supabase.from('village_profile').select('*').limit(1).maybeSingle(),
        supabase.from('complaints').select('*').order('created_at', { ascending: false }),
        supabase.from('complaint_timeline').select('*').order('created_at', { ascending: true }),
        supabase.from('works').select('*').order('updated_at', { ascending: false }),
        supabase.from('schemes').select('*').eq('is_active', true).order('updated_at', { ascending: false }),
        supabase.from('notices').select('*').eq('status', 'Sent').order('created_at', { ascending: false }),
        supabase.from('financial_transactions').select('*').order('tx_date', { ascending: false }),
        supabase.from('waste_schedules').select('*').order('ward', { ascending: true }),
        supabase.from('gram_sabha_meetings').select('*').order('meeting_date', { ascending: false }),
      ]);

      const timelines = tlRes.data || [];
      const complaints: Complaint[] = (cRes.data || []).map((c: Record<string, unknown>) => ({
        ...(c as unknown as Complaint),
        title_mr: (c.title_mr as string) || (c.title as string),
        description_mr: (c.description_mr as string) || (c.description as string),
        photo_urls: (c.photo_urls as string[]) || [],
        timeline: timelines.filter((t: Record<string, unknown>) => t.complaint_id === c.id),
      }));

      return {
        village: (vRes.data as VillageProfile) || SEED_VILLAGE,
        complaints: complaints.length ? complaints : memoryComplaints,
        works: (wRes.data as WorkItem[])?.length ? (wRes.data as WorkItem[]) : SEED_WORKS,
        schemes: (sRes.data as Scheme[])?.length ? (sRes.data as Scheme[]) : SEED_SCHEMES,
        notices: (nRes.data as Notice[])?.length ? (nRes.data as Notice[]) : SEED_NOTICES,
        certificates: memoryCertificates,
        finance: (fRes.data as FinancialTransaction[])?.length ? (fRes.data as FinancialTransaction[]) : SEED_FINANCE,
        waste: (wsRes.data as WasteSchedule[])?.length ? (wsRes.data as WasteSchedule[]) : SEED_WASTE,
        sabha: (sbRes.data as GramSabhaMeeting[])?.length ? (sbRes.data as GramSabhaMeeting[]) : SEED_SABHA,
        utilities: SEED_UTILITIES,
        emergency_services: memoryEmergency,
        sign_requests: memorySignRequests,
        connectionMode: 'supabase',
      };
    } catch {
      // Fall through to Local Bridge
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
  const id = typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `cmp-${Date.now()}`;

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
    timeline: [
      {
        id: `tl-${Date.now()}`,
        complaint_id: id,
        status: 'Pending',
        stage_title_en: 'Complaint Registered',
        stage_title_mr: 'तक्रार नोंदवली',
        note: 'नागरिक वेब ॲपद्वारे तक्रार नोंदवली.',
        actor_name: input.citizen_name,
        created_at: now,
      },
    ],
  };

  memoryComplaints = [newComplaint, ...memoryComplaints];

  if (isSupabaseConfigured && supabase) {
    try {
      const { data: sessionData } = await supabase.auth.getSession();
      if (sessionData.session) {
        await supabase.from('complaints').insert({
          ...newComplaint,
          source_channel: 'web',
        });
      }
    } catch {
      // Ignore offline
    }
  }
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
    // Update in-memory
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
      id: `cert-${Date.now()}`,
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
      id: `sig-${Date.now()}`,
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
    memorySignRequests = [item, ...memorySignRequests];
    return item;
  }
}

export function getCitizenProfile(): CitizenProfile {
  return memoryProfile;
}

export function saveCitizenProfile(profile: CitizenProfile): void {
  memoryProfile = { ...profile };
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
    memoryComplaints = memoryComplaints.map((c) =>
      c.id === complaintId
        ? {
            ...c,
            status: confirmed ? 'Resolved' : 'Pending',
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
  } finally {
    clearTimeout(timer);
  }
}

export async function registerCitizenAccount(input: {
  full_name: string;
  voter_id: string;
  password: string;
  phone?: string;
  ward?: number;
  photo_data_url?: string;
}): Promise<CitizenAuthResult> {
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
    const cleanVid = input.voter_id.trim().toUpperCase();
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
  } finally {
    clearTimeout(timer);
  }
}

export async function checkCitizenApprovalStatus(voterId: string): Promise<CitizenAuthResult | null> {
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
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  try {
    const res = await fetch(`${BRIDGE_BASE}/api/ai/transcribe`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ audio_b64: audioBase64, mime_type: mimeType, lang }),
      signal: controller.signal,
    });
    if (!res.ok) {
      const errBody = (await res.json().catch(() => ({}))) as { detail?: string };
      throw new Error(errBody.detail || `HTTP ${res.status}`);
    }
    return (await res.json()) as { text: string; model: string };
  } finally {
    clearTimeout(timer);
  }
}

export async function verifyDocumentToken(rawToken: string): Promise<VerificationRecord | null> {
  const token = rawToken.trim();
  if (!token) return null;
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
