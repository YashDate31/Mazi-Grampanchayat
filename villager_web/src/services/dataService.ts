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

const LS_KEYS = {
  complaints: 'mazi_gp_complaints_v1',
  certs: 'mazi_gp_certs_v1',
  profile: 'mazi_gp_citizen_profile_v1',
};

function readLocal<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function writeLocal<T>(key: string, value: T): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota errors
  }
}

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
  isCloudConnected: boolean;
}

export async function loadVillageSnapshot(): Promise<VillageSnapshot> {
  const localComplaints = readLocal<Complaint[]>(LS_KEYS.complaints, SEED_COMPLAINTS);
  const localCerts = readLocal<CertificateApplication[]>(LS_KEYS.certs, SEED_CERTIFICATES);

  if (!isSupabaseConfigured || !supabase) {
    return {
      village: SEED_VILLAGE,
      complaints: localComplaints,
      works: SEED_WORKS,
      schemes: SEED_SCHEMES,
      notices: SEED_NOTICES,
      certificates: localCerts,
      finance: SEED_FINANCE,
      waste: SEED_WASTE,
      sabha: SEED_SABHA,
      isCloudConnected: false,
    };
  }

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
    ] = await Promise.all([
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
      complaints: complaints.length ? complaints : localComplaints,
      works: (wRes.data as WorkItem[])?.length ? (wRes.data as WorkItem[]) : SEED_WORKS,
      schemes: (sRes.data as Scheme[])?.length ? (sRes.data as Scheme[]) : SEED_SCHEMES,
      notices: (nRes.data as Notice[])?.length ? (nRes.data as Notice[]) : SEED_NOTICES,
      certificates: localCerts,
      finance: (fRes.data as FinancialTransaction[])?.length ? (fRes.data as FinancialTransaction[]) : SEED_FINANCE,
      waste: (wsRes.data as WasteSchedule[])?.length ? (wsRes.data as WasteSchedule[]) : SEED_WASTE,
      sabha: (sbRes.data as GramSabhaMeeting[])?.length ? (sbRes.data as GramSabhaMeeting[]) : SEED_SABHA,
      isCloudConnected: true,
    };
  } catch {
    return {
      village: SEED_VILLAGE,
      complaints: localComplaints,
      works: SEED_WORKS,
      schemes: SEED_SCHEMES,
      notices: SEED_NOTICES,
      certificates: localCerts,
      finance: SEED_FINANCE,
      waste: SEED_WASTE,
      sabha: SEED_SABHA,
      isCloudConnected: false,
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
  const existing = readLocal<Complaint[]>(LS_KEYS.complaints, SEED_COMPLAINTS);
  const seq = 488 + existing.length;
  const now = new Date().toISOString();
  const sla = new Date(Date.now() + 3 * 86400000).toISOString();
  const id = crypto.randomUUID ? crypto.randomUUID() : `cmp-${Date.now()}`;

  const deptMap: Record<ComplaintCategory, string> = {
    'Water Supply': 'पाणीपुरवठा विभाग (Water Dept.)',
    'Street Light': 'विद्युत विभाग (Electricity Dept.)',
    Road: 'रस्ते विभाग (Road Dept.)',
    Sanitation: 'स्वच्छता विभाग (Sanitation)',
    Drainage: 'ग्रामसेवक (Drainage)',
    Environment: 'वन व पर्यावरण (Forestry)',
    'Animal Control': 'पशु नियंत्रण (Animal Control)',
    Other: 'ग्रामपंचायत कार्यालय',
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
        note: 'नागरिक वेब ॲपद्वारे तक्रार यशस्वीपणे नोंदवली.',
        actor_name: input.citizen_name,
        created_at: now,
      },
    ],
  };

  writeLocal(LS_KEYS.complaints, [newComplaint, ...existing]);

  if (isSupabaseConfigured && supabase) {
    try {
      const { data: sessionData } = await supabase.auth.getSession();
      if (sessionData.session) {
        await supabase.from('complaints').insert({
          id: newComplaint.id,
          ticket_number: newComplaint.ticket_number,
          citizen_name: newComplaint.citizen_name,
          citizen_phone: newComplaint.citizen_phone,
          citizen_preferred_lang: newComplaint.citizen_preferred_lang,
          ward: newComplaint.ward,
          location_text: newComplaint.location_text,
          category: newComplaint.category,
          title: newComplaint.title,
          title_mr: newComplaint.title_mr,
          description: newComplaint.description,
          description_mr: newComplaint.description_mr,
          photo_urls: newComplaint.photo_urls,
          priority: newComplaint.priority,
          status: newComplaint.status,
          assigned_department: newComplaint.assigned_department,
          sla_deadline: newComplaint.sla_deadline,
          source_channel: 'web',
        });
      }
    } catch {
      // Saved locally as resilient offline fallback
    }
  }

  return newComplaint;
}

export function saveComplaintFeedback(complaintId: string, rating: number, feedback: string): Complaint[] {
  const list = readLocal<Complaint[]>(LS_KEYS.complaints, SEED_COMPLAINTS);
  const updated = list.map((c) =>
    c.id === complaintId ? { ...c, citizen_rating: rating, citizen_feedback: feedback } : c
  );
  writeLocal(LS_KEYS.complaints, updated);
  return updated;
}

export function createCertificateRequest(input: {
  applicant_name: string;
  applicant_phone: string;
  ward: number;
  certificate_type: string;
  docs: string[];
}): CertificateApplication {
  const existing = readLocal<CertificateApplication[]>(LS_KEYS.certs, SEED_CERTIFICATES);
  const item: CertificateApplication = {
    id: `cert-${Date.now()}`,
    application_no: `CERT${new Date().getFullYear()}-${124 + existing.length}`,
    applicant_name: input.applicant_name,
    applicant_phone: input.applicant_phone,
    ward: input.ward,
    certificate_type: input.certificate_type,
    submitted_doc_checklist: input.docs,
    status: 'Pending',
    remarks: 'ऑनलाइन अर्ज प्राप्त — तपासणी प्रलंबित',
    applied_at: new Date().toISOString(),
  };
  writeLocal(LS_KEYS.certs, [item, ...existing]);
  return item;
}

export function getCitizenProfile(): CitizenProfile {
  return readLocal<CitizenProfile>(LS_KEYS.profile, SEED_CITIZEN);
}

export function saveCitizenProfile(profile: CitizenProfile): void {
  writeLocal(LS_KEYS.profile, profile);
}
