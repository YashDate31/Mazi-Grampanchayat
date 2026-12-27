import type { LangCode, Scheme } from '../types/database';
import { getBridgeBaseUrl, isLocalBridgeEnabled, type VillageSnapshot } from './dataService';

const GROQ_KEY = import.meta.env.VITE_GROQ_API_KEY?.trim() || '';
const GROQ_MODEL = import.meta.env.VITE_GROQ_MODEL?.trim() || 'openai/gpt-oss-120b';
const GEMINI_KEY = import.meta.env.VITE_GEMINI_API_KEY?.trim() || '';
const GEMINI_MODEL = import.meta.env.VITE_GEMINI_MODEL?.trim() || 'gemini-2.5-flash';
const IS_TEST = import.meta.env.MODE === 'test';

export function isGroqEnabled(): boolean {
  return Boolean(GROQ_KEY);
}

export async function askGramMitra(
  query: string,
  lang: LangCode,
  snapshot: VillageSnapshot,
  history: Array<{ role: 'user' | 'bot'; text: string }> = []
): Promise<string> {
  const q = query.trim();
  if (!q) return '';

  const context = {
    village: `${snapshot.village.village_name_en} (${snapshot.village.village_name_mr}), Tal. ${snapshot.village.taluka_en}, Dist. ${snapshot.village.district_en}`,
    helpline: snapshot.village.helpline_phone,
    notices: snapshot.notices.slice(0, 6).map((n) => ({
      title_mr: n.title_mr,
      title_en: n.title_en,
      body_mr: n.body_mr,
      audience: n.target_audience,
    })),
    schemes: snapshot.schemes.slice(0, 8).map((s) => ({
      name_mr: s.name_mr,
      name_en: s.name_en,
      benefit: s.benefit_amount_text,
      eligibility_mr: s.eligibility_mr,
      docs_mr: s.required_documents_mr,
    })),
    complaints: snapshot.complaints.slice(0, 10).map((c) => ({
      ticket: c.ticket_number,
      title_mr: c.title_mr,
      status: c.status,
      dept: c.assigned_department,
      ward: c.ward,
    })),
    works: snapshot.works.slice(0, 8).map((w) => ({
      code: w.work_code,
      title_mr: w.title_mr,
      progress: `${w.progress_percent}%`,
      status: w.status,
      cost: w.estimated_cost,
      ward: w.ward,
    })),
    utilities: (snapshot.utilities || []).map((u) => ({
      name: u.label_mr,
      status: u.status,
      detail: u.detail_mr,
    })),
    emergency_services: (snapshot.emergency_services || []).slice(0, 8).map((e) => ({
      name: e.name_mr,
      category: e.category,
      phone: e.contact_number,
      availability: e.availability,
    })),
    gram_sabha: snapshot.sabha.slice(0, 4).map((m) => ({
      title: m.title_mr,
      date: m.meeting_date,
      venue: m.venue,
    })),
  };

  if (!IS_TEST) {
    // 1. Live Groq LLM (Browser Direct via VITE_GROQ_API_KEY)
    if (GROQ_KEY) {
      const models = GROQ_MODEL === 'openai/gpt-oss-20b' ? [GROQ_MODEL] : [GROQ_MODEL, 'openai/gpt-oss-20b'];
      for (const modelId of models) {
        try {
          const messages = [
            {
              role: 'system',
              content:
                `You are "Gram Mitra AI" (ग्राम मित्र), the official 24x7 helpful Grampanchayat assistant for ${snapshot.village.village_name_en} (${snapshot.village.village_name_mr}). ` +
                `Prefer ${lang === 'mr' ? 'polite natural Marathi (Devanagari)' : 'clear concise English'} (or match the citizen's language if they write in English/Marathi/Hinglish). ` +
                `Answer accurately using this live village data (cite ticket numbers, scheme names, emergency numbers, and work progress directly). ` +
                `FORMATTING RULES (mobile chat drawer): NEVER use wide Markdown pipe tables (| col | col |). ` +
                `Start with a direct 1-line bold answer, then use clean short bullets (- **Item:** detail). Keep replies scannable and concise:\n` +
                JSON.stringify(context),
            },
            ...history.slice(-6).map((h) => ({
              role: h.role === 'bot' ? 'assistant' : 'user',
              content: h.text,
            })),
            { role: 'user', content: q },
          ];
          const payload: Record<string, unknown> = {
            model: modelId,
            messages,
            max_completion_tokens: 750,
            temperature: 0.3,
          };
          if (modelId.includes('gpt-oss')) {
            payload.reasoning_effort = 'low';
          }
          const resp = await fetch('https://api.groq.com/openai/v1/chat/completions', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              Authorization: `Bearer ${GROQ_KEY}`,
            },
            body: JSON.stringify(payload),
          });
          if (resp.ok) {
            const data = await resp.json();
            const text = data?.choices?.[0]?.message?.content?.trim();
            if (text) return text;
          }
        } catch {
          // try backup model or Local Bridge proxy below
        }
      }
    }

    // 2. Local Sync Bridge Groq Proxy (/api/ai/chat — only in local dev desktop browser)
    if (isLocalBridgeEnabled()) {
      try {
        const bridgeResp = await fetch(`${getBridgeBaseUrl()}/api/ai/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: q, lang, history: history.slice(-6) }),
        });
        if (bridgeResp.ok) {
          const data = await bridgeResp.json();
          if (data?.reply) return String(data.reply);
        }
      } catch {
        // continue to Gemini or offline fallback
      }
    }

    // 3. Optional Gemini Free Tier REST call if configured
    if (GEMINI_KEY) {
      try {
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
                      text: `You are "Gram Mitra" (ग्राम मित्र), assistant for Gram Panchayat ${snapshot.village.village_name_en}. Reply concisely in ${lang === 'mr' ? 'polite Marathi (Devanagari)' : 'clear English'} using this live village data:\n${JSON.stringify(context)}\n\nVillager question: ${q}`,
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
        // Fallback cleanly to offline RAG assistant below
      }
    }
  }

  // 4. Built-in Offline RAG Fallback
  const low = q.toLowerCase();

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
    const names = snapshot.schemes
      .map((s) => (lang === 'mr' ? `• ${s.name_mr} (${s.benefit_amount_text})` : `• ${s.name_en} (${s.benefit_amount_text})`))
      .join('\n');
    return lang === 'mr' ? `उपलब्ध प्रमुख सरकारी योजना:\n${names}` : `Available Government Schemes:\n${names}`;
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
