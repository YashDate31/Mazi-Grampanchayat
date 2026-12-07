import type {
  CertificateApplication,
  CitizenProfile,
  Complaint,
  ComplaintCategory,
  FinancialTransaction,
  GramSabhaMeeting,
  LangCode,
  Notice,
  Scheme,
  VillageProfile,
  WasteSchedule,
  WorkItem,
} from '../types/database';
import {
  SEED_CERTIFICATES,
  SEED_CITIZEN,
  SEED_COMPLAINTS,
  SEED_FINANCE,
  SEED_NOTICES,
  SEED_SABHA,
  SEED_SCHEMES,
  SEED_VILLAGE,
  SEED_WASTE,
  SEED_WORKS,
} from './seedData';
import { isSupabaseConfigured, supabase } from './supabaseClient';

const BRIDGE_BASE = import.meta.env.VITE_LOCAL_BRIDGE_URL?.trim() || 'http://127.0.0.1:8787';

// In-memory fallback store (used only if both Local Bridge and Supabase are unavailable)
let memoryComplaints: Complaint[] = [...SEED_COMPLAINTS];
let memoryCertificates: CertificateApplication[] = [...SEED_CERTIFICATES];
let memoryProfile: CitizenProfile = { ...SEED_CITIZEN };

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
  connectionMode: 'supabase' | 'local_bridge' | 'offline_memory';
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
    memoryCertificates = data.certificates;
    return { ...data, connectionMode: 'local_bridge' };
  } catch {
    // 3. In-memory fallback (unit tests or standalone preview)
    return {
      village: SEED_VILLAGE,
      complaints: memoryComplaints,
      works: SEED_WORKS,
      schemes: SEED_SCHEMES,
      notices: SEED_NOTICES,
      certificates: memoryCertificates,
      finance: SEED_FINANCE,
      waste: SEED_WASTE,
      sabha: SEED_SABHA,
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
      status: 'Pending',
      remarks: 'ऑनलाइन अर्ज प्राप्त — तपासणी प्रलंबित',
      applied_at: new Date().toISOString(),
    };
    memoryCertificates = [item, ...memoryCertificates];
    return item;
  }
}

export function getCitizenProfile(): CitizenProfile {
  return memoryProfile;
}

export function saveCitizenProfile(profile: CitizenProfile): void {
  memoryProfile = { ...profile };
}
