import type { LangCode, Scheme } from '../types/database';
import type { VillageSnapshot } from './dataService';

const GEMINI_KEY = import.meta.env.VITE_GEMINI_API_KEY?.trim() || '';
const GEMINI_MODEL = import.meta.env.VITE_GEMINI_MODEL?.trim() || 'gemini-2.5-flash';

export async function askGramMitra(
  query: string,
  lang: LangCode,
  snapshot: VillageSnapshot
): Promise<string> {
  const q = query.trim();
  if (!q) return '';

  // 1. Live Gemini Free Tier REST call when VITE_GEMINI_API_KEY is configured
  if (GEMINI_KEY) {
    try {
      const context = {
        village: snapshot.village.village_name_mr,
        notices: snapshot.notices.map((n) => ({ title: n.title_mr, body: n.body_mr })),
        schemes: snapshot.schemes.map((s) => ({
          name: s.name_mr,
          benefit: s.benefit_amount_text,
          docs: s.required_documents_mr,
        })),
        openComplaints: snapshot.complaints.slice(0, 6).map((c) => ({
          ticket: c.ticket_number,
          title: c.title_mr,
          status: c.status,
          ward: c.ward,
        })),
        works: snapshot.works.map((w) => ({
          title: w.title_mr,
          progress: `${w.progress_percent}%`,
          status: w.status,
        })),
      };

      const resp = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/${GEMINI_MODEL}:generateContent?key=${encodeURIComponent(GEMINI_KEY)}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            contents: [
              {
                parts: [
                  {
                    text: `You are "Gram Mitra" (ग्राम मित्र), the friendly digital assistant for Gram Panchayat ${snapshot.village.village_name_en}. Reply concisely in ${lang === 'mr' ? 'polite Marathi (Devanagari)' : 'clear English'} using ONLY this live village data:\n${JSON.stringify(context)}\n\nVillager question: ${q}`,
                  },
                ],
              },
            ],
          }),
        }
      );

      if (resp.ok) {
        const data = await resp.json();
        const text = data?.candidates?.[0]?.content?.parts?.[0]?.text;
        if (text) return text;
      }
    } catch {
      // Fallback cleanly to ₹0 offline assistant below
    }
  }

  // 2. ₹0 Built-in Offline RAG Fallback
  const low = q.toLowerCase();

  // Ticket status lookup (#GP2026-0487 or 0487)
  const ticketMatch = q.match(/(?:#?gp\d{4}-)?(\d{4})/i);
  if (ticketMatch) {
    const num = ticketMatch[1];
    const found = snapshot.complaints.find((c) => c.ticket_number.includes(num));
    if (found) {
      return lang === 'mr'
        ? `तक्रार ${found.ticket_number} (${found.title_mr}) सध्या "${found.status}" स्थितीत आहे. विभाग: ${found.assigned_department}.`
        : `Complaint ${found.ticket_number} (${found.title}) is currently "${found.status}" under ${found.assigned_department}.`;
    }
  }

  if (/water|pani|पाणी|notice|सूचना|sabha|ग्रामसभा/.test(low)) {
    const first = snapshot.notices[0];
    if (first) {
      return lang === 'mr'
        ? `ताजी सूचना: ${first.title_mr} — ${first.body_mr}`
        : `Latest Notice: ${first.title_en} — ${first.body_en}`;
    }
  }

  if (/scheme|yojana|योजना|farmer|शेतकरी|घरकुल|solar|पंप|scholarship/.test(low)) {
    const names = snapshot.schemes.map((s) => (lang === 'mr' ? `• ${s.name_mr} (${s.benefit_amount_text})` : `• ${s.name_en} (${s.benefit_amount_text})`)).join('\n');
    return lang === 'mr'
      ? `उपलब्ध प्रमुख सरकारी योजना:\n${names}`
      : `Available Government Schemes:\n${names}`;
  }

  if (/fund|budget|निधी|खर्च|work|काम|road|रस्ता/.test(low)) {
    const rec = snapshot.finance.filter((f) => f.tx_type === 'income').reduce((a, b) => a + b.amount, 0);
    const exp = snapshot.finance.filter((f) => f.tx_type === 'expense').reduce((a, b) => a + b.amount, 0);
    return lang === 'mr'
      ? `अवसरी खुर्द ग्रामपंचायत निधी: प्राप्त ₹${(rec / 100000).toFixed(2)} लाख | खर्च ₹${(exp / 100000).toFixed(2)} लाख. सध्या ${snapshot.works.length} विकासकामे नोंदवली आहेत.`
      : `Awasari Khurd Funds: Received ₹${(rec / 100000).toFixed(2)} Lakh | Spent ₹${(exp / 100000).toFixed(2)} Lakh. ${snapshot.works.length} public works tracked.`;
  }

  return lang === 'mr'
    ? 'नमस्कार! तुम्ही तक्रार क्रमांक (उदा. 0487), पाणीपुरवठा सूचना, सरकारी योजना किंवा निधीबद्दल विचारू शकता.'
    : 'Namaskar! You can ask me about a complaint ticket (e.g. 0487), water notices, government schemes, or village funds.';
}

export function matchEligibleSchemes(
  schemes: Scheme[],
  answers: { occupation: string; category: string; need: string }
): Scheme[] {
  const tags = new Set<string>();
  if (answers.occupation === 'farmer') tags.add('farmer');
  if (answers.occupation === 'student') tags.add('student');
  if (answers.category === 'bpl') tags.add('bpl');
  if (answers.need === 'housing') tags.add('housing');
  if (answers.need === 'solar') tags.add('solar');

  const matched = schemes.filter((s) => s.eligibility_tags.some((t) => tags.has(t)));
  return matched.length ? matched : schemes.slice(0, 2);
}
