import React, { useState } from 'react';
import { StatusPill } from '../components/StatusPill';
import { useLanguage } from '../context/LanguageContext';
import { createSignRequest, getCitizenProfile } from '../services/dataService';
import type { DocumentSignRequest } from '../types/database';
import { readAndCompressAttachment } from '../utils/fileCompression';

interface DocSigningPageProps {
  requests: DocumentSignRequest[];
  onCreated: (req: DocumentSignRequest) => void;
}

export const DocSigningPage: React.FC<DocSigningPageProps> = ({ requests, onCreated }) => {
  const { lang, t } = useLanguage();
  const profile = getCitizenProfile();

  const [docTitle, setDocTitle] = useState('');
  const [authority, setAuthority] = useState('Sarpanch');
  const [notes, setNotes] = useState('');
  const [fileName, setFileName] = useState('');
  const [fileDataUrl, setFileDataUrl] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    if (!docTitle.trim()) {
      setErr(lang === 'mr' ? 'कृपया दस्तऐवजाचे नाव लिहा.' : 'Please enter the document title.');
      return;
    }
    setSubmitting(true);
    try {
      const created = await createSignRequest({
        citizen_name: profile.full_name,
        citizen_phone: profile.phone,
        ward: profile.ward || 1,
        document_title: docTitle.trim(),
        signatory_role: authority,
        citizen_notes: notes.trim(),
        original_doc_name: fileName || 'document_request.txt',
        original_doc_data_url: fileDataUrl,
      });
      onCreated(created);
      setDocTitle('');
      setNotes('');
      setFileName('');
      setFileDataUrl('');
      setMsg(
        lang === 'mr'
          ? `दस्तऐवज ${created.request_no} डिजिटल स्वाक्षरीसाठी पाठवला गेला!`
          : `Request ${created.request_no} sent for digital signature!`
      );
    } catch {
      setErr(
        lang === 'mr'
          ? 'विनंती पाठवताना त्रुटी आली. कृपया पुन्हा प्रयत्न करा.'
          : 'Failed to send E-Sign request. Please try again.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="p-4 flex flex-col gap-4">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">{t('signingTitle')}</h1>
        <p className="text-[12px] text-on-surface-variant">{t('signingSub')}</p>
      </div>

      <form onSubmit={(e) => void handleSubmit(e)} className="bg-surface-container border border-outline rounded-xl p-3.5 space-y-3">
        <div className="text-[14px] font-bold text-on-surface">
          {lang === 'mr' ? 'नवीन डिजिटल स्वाक्षरी विनंती' : 'Send Document for Official E-Sign'}
        </div>

        <div>
          <label className="block text-[12px] font-semibold text-on-surface mb-1">
            {lang === 'mr' ? 'दस्तऐवज / अर्जाचे नाव *' : 'Document Title / Purpose *'}
          </label>
          <input
            type="text"
            value={docTitle}
            onChange={(e) => setDocTitle(e.target.value)}
            placeholder={lang === 'mr' ? 'उदा. शेत रस्ता ना-हरकत अर्ज / बोनाफाईड' : 'e.g. Farm Road NOC / Bonafide Letter'}
            className="w-full rounded-md border-outline text-[13.5px]"
          />
        </div>

        <div>
          <label className="block text-[12px] font-semibold text-on-surface mb-1">
            {lang === 'mr' ? 'कोणाची स्वाक्षरी हवी? (अधिकारी)' : 'Signatory Authority Needed'}
          </label>
          <select
            value={authority}
            onChange={(e) => setAuthority(e.target.value)}
            className="w-full rounded-md border-outline text-[13.5px]"
          >
            <option value="Sarpanch">{lang === 'mr' ? 'सरपंच (Sarpanch)' : 'Sarpanch'}</option>
            <option value="Gram Sevak">{lang === 'mr' ? 'ग्रामसेवक (Gram Sevak)' : 'Gram Sevak'}</option>
            <option value="Talathi">{lang === 'mr' ? 'तलाठी (Talathi)' : 'Talathi'}</option>
            <option value="Sarpanch & Gram Sevak">{lang === 'mr' ? 'सरपंच व ग्रामसेवक दोघे' : 'Sarpanch & Gram Sevak'}</option>
          </select>
        </div>

        <div>
          <label className="block text-[12px] font-semibold text-on-surface mb-1">
            {lang === 'mr' ? 'दस्तऐवज अपलोड करा (फोटो / PDF)' : 'Upload Document (Image / PDF)'}
          </label>
          <input
            type="file"
            accept="image/*,application/pdf,.txt"
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              setErr('');
              const res = await readAndCompressAttachment(f, lang);
              if (res.error) {
                setErr(res.error);
                e.target.value = '';
                return;
              }
              setFileName(f.name);
              setFileDataUrl(res.dataUrl);
            }}
            className="block w-full text-[12px] text-on-surface-variant"
          />
          {fileName && (
            <div className="inline-flex items-center gap-1 text-[11px] text-primary font-semibold mt-1">
              <span className="material-symbols-outlined text-[14px]">attach_file</span>
              {fileName}
            </div>
          )}
        </div>

        <textarea
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder={lang === 'mr' ? 'अतिरिक्त माहिती किंवा टीप (ऐच्छिक)...' : 'Optional notes for official...'}
          className="w-full rounded-md border-outline text-[13px]"
        />

        <button
          type="submit"
          disabled={submitting}
          className="w-full py-2.5 rounded-lg bg-primary text-on-primary text-[13.5px] font-bold disabled:opacity-60"
        >
          {submitting ? '...' : lang === 'mr' ? 'स्वाक्षरीसाठी पाठवा' : 'Send for E-Sign'}
        </button>

        {err && <div className="text-[12.5px] font-semibold text-error">{err}</div>}
        {msg && <div className="text-[12.5px] font-semibold text-success">{msg}</div>}
      </form>

      <div className="space-y-2.5">
        <h2 className="text-[15px] font-bold text-on-surface">
          {lang === 'mr' ? 'माझ्या स्वाक्षरी विनंत्या' : 'Document E-Sign Requests'}
        </h2>

        {requests.map((r) => (
          <div key={r.id} className="bg-surface-container border border-outline rounded-xl p-3.5 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] font-metric font-bold text-primary">{r.request_no}</span>
              <StatusPill status={r.status} />
            </div>
            <div className="text-[14.5px] font-bold text-on-surface">{r.document_title}</div>
            <div className="text-[12px] text-on-surface-variant">
              {r.citizen_name} • {lang === 'mr' ? 'स्वाक्षरी:' : 'Signatory:'} <b>{r.signatory_role}</b>
            </div>
            {r.official_remarks && (
              <div className="text-[12px] text-muted bg-surface p-2 rounded-md border border-outline-variant">
                {r.official_remarks}
              </div>
            )}
            {r.status === 'Signed' && r.signed_doc_data_url && (
              <div className="space-y-2 pt-1">
                {r.signature_hash && (
                  <div className="text-[11px] font-metric text-success font-bold">
                    ✓ Digitally Signed by {r.signed_by_name} • Hash: {r.signature_hash}
                  </div>
                )}
                {r.signed_doc_data_url.startsWith('data:image/') && (
                  <img
                    src={r.signed_doc_data_url}
                    alt={`Signed ${r.document_title}`}
                    className="w-full max-h-64 object-contain rounded-lg border border-primary bg-white"
                  />
                )}
                <a
                  href={r.signed_doc_data_url}
                  download={
                    r.signed_doc_data_url.startsWith('data:image/')
                      ? `${r.request_no}_Signed_Attachment.png`
                      : `${r.request_no}_Signed.pdf`
                  }
                  className="inline-flex items-center justify-center gap-1.5 w-full py-2 rounded-lg bg-primary text-on-primary text-[12.5px] font-bold"
                >
                  <span className="material-symbols-outlined text-[17px]">download</span>
                  {r.signed_doc_data_url.startsWith('data:image/')
                    ? lang === 'mr'
                      ? 'स्वाक्षरी केलेले दस्तऐवज (PNG) डाउनलोड करा'
                      : 'Download Signed Attachment (Image)'
                    : lang === 'mr'
                      ? 'डिजिटल स्वाक्षरी केलेले PDF डाउनलोड करा'
                      : 'Download Signed Attachment (PDF)'}
                </a>
              </div>
            )}
          </div>
        ))}
        {requests.length === 0 && (
          <div className="bg-surface-container border border-outline rounded-xl p-5 text-center text-[13px] text-muted">
            {lang === 'mr' ? 'अद्याप कोणतीही ई-स्वाक्षरी विनंती नाही.' : 'No E-Sign requests submitted yet.'}
          </div>
        )}
      </div>
    </div>
  );
};
