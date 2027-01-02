import React, { useEffect, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import type { Complaint } from '../types/database';
import { StatusPill } from './StatusPill';

interface ComplaintDetailModalProps {
  complaint: Complaint | null;
  helplinePhone?: string;
  onClose: () => void;
  onSubmitFeedback: (complaintId: string, rating: number, feedback: string) => Promise<void> | void;
  onVerifyResolution?: (complaintId: string, confirmed: boolean, note?: string) => Promise<void> | void;
}

export const ComplaintDetailModal: React.FC<ComplaintDetailModalProps> = ({
  complaint,
  helplinePhone = '+912133224100',
  onClose,
  onSubmitFeedback,
  onVerifyResolution,
}) => {
  const { lang, t } = useLanguage();
  const [rating, setRating] = useState(5);
  const [feedback, setFeedback] = useState('');
  const [feedbackSaved, setFeedbackSaved] = useState(false);
  const [actionError, setActionError] = useState('');

  useEffect(() => {
    setRating(complaint?.citizen_rating || 5);
    setFeedback('');
    setFeedbackSaved(false);
    setActionError('');
  }, [complaint?.id, complaint?.citizen_rating]);

  useEffect(() => {
    if (!complaint) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [complaint, onClose]);

  if (!complaint) return null;

  const timelineEntries = complaint.timeline || [];
  const hasAssignedStage = timelineEntries.length > 1 || Boolean(complaint.assigned_department);
  const isInProgressOrDone =
    complaint.status === 'In Progress' || complaint.status === 'Resolved' || complaint.status === 'Rejected';
  const isFinalDone = complaint.status === 'Resolved' || complaint.status === 'Rejected';

  const stages = [
    {
      key: 'registered',
      mr: 'तक्रार नोंदवली',
      en: 'Complaint Registered',
      note: timelineEntries[0]?.note || `${complaint.created_at.slice(0, 10)}`,
      done: true,
    },
    {
      key: 'assigned',
      mr: 'विभागाकडे पाठवली',
      en: 'Forwarded to Department',
      note: complaint.assigned_department,
      done: hasAssignedStage,
    },
    {
      key: 'progress',
      mr: 'काम सुरू झाले',
      en: 'Work Started',
      note: timelineEntries.find((e) => e.status === 'In Progress')?.note || '',
      done: isInProgressOrDone,
    },
    {
      key: 'resolved',
      mr: complaint.status === 'Rejected' ? 'तक्रार नाकारली / बंद' : 'काम पूर्ण',
      en: complaint.status === 'Rejected' ? 'Closed / Rejected' : 'Work Completed',
      note: timelineEntries.find((e) => e.status === 'Resolved' || e.status === 'Rejected')?.note || '',
      done: isFinalDone,
    },
  ];

  return (
    <div
      className="fixed inset-0 z-50 flex justify-center items-end bg-black/40"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-full max-w-[430px] bg-surface rounded-t-xl max-h-[90vh] flex flex-col overflow-hidden">
        <div className="px-4 py-3 bg-surface-container border-b border-outline flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button type="button" onClick={onClose} aria-label={t('back')} className="text-on-surface">
              <span className="material-symbols-outlined text-[22px]">arrow_back</span>
            </button>
            <h2 className="text-[16px] font-bold text-on-surface">{t('complaintDetail')}</h2>
          </div>
          <StatusPill status={complaint.status} />
        </div>

        <div className="p-4 overflow-y-auto space-y-3">
          <div className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-1.5">
            <div className="text-[12px] font-metric text-muted">{complaint.ticket_number}</div>
            <h3 className="text-[16px] font-bold text-on-surface">
              {lang === 'mr' ? complaint.title_mr : complaint.title}
            </h3>
            <div className="text-[12.5px] text-on-surface-variant flex items-center gap-1">
              <span className="material-symbols-outlined text-[15px] text-primary">location_on</span>
              {complaint.location_text}
            </div>
            <div className="text-[12.5px] text-on-surface-variant flex items-center gap-1">
              <span className="material-symbols-outlined text-[15px] text-muted">person</span>
              {complaint.citizen_name} ({complaint.citizen_phone})
            </div>
          </div>

          <div className="bg-surface-container border border-outline rounded-lg p-3.5">
            <h4 className="text-[13px] font-bold text-on-surface mb-1">{t('complaintDesc')}</h4>
            <p className="text-[13px] text-on-surface-variant leading-relaxed">
              {lang === 'mr' ? complaint.description_mr : complaint.description}
            </p>
            {(complaint.photo_urls.length > 0 || (complaint.after_photo_urls && complaint.after_photo_urls.length > 0)) && (
              <div className="mt-2.5 grid grid-cols-2 gap-2">
                {complaint.photo_urls.length > 0 && (
                  <div>
                    <div className="text-[10.5px] font-semibold text-muted mb-1">{t('beforePhoto')}</div>
                    <img
                      src={complaint.photo_urls[0]}
                      alt={complaint.title}
                      className="w-full h-28 object-cover rounded-md border border-outline"
                    />
                  </div>
                )}
                {complaint.after_photo_urls && complaint.after_photo_urls.length > 0 && (
                  <div>
                    <div className="text-[10.5px] font-semibold text-success mb-1">{t('afterPhoto')}</div>
                    <img
                      src={complaint.after_photo_urls[0]}
                      alt="After Proof"
                      className="w-full h-28 object-cover rounded-md border border-primary"
                    />
                  </div>
                )}
              </div>
            )}
          </div>

          {complaint.status === 'Resolved' && onVerifyResolution && (
            <div className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2">
              {complaint.citizen_verified === true ? (
                <div className="text-[12.5px] font-bold text-success">{t('citizenVerifiedMsg')}</div>
              ) : (
                <div className="flex flex-col gap-2">
                  <div className="text-[12.5px] font-bold text-on-surface">
                    {lang === 'mr' ? 'तुमच्या तक्रारीचे काम पूर्ण झाले का?' : 'Is this issue resolved properly?'}
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => void onVerifyResolution(complaint.id, true)}
                      className="flex-1 py-2 rounded-lg bg-primary text-on-primary text-[12px] font-bold"
                    >
                      {t('confirmFixedBtn')}
                    </button>
                    <button
                      type="button"
                      onClick={() => void onVerifyResolution(complaint.id, false, 'Not satisfied — re-opened by citizen')}
                      className="flex-1 py-2 rounded-lg bg-tile-rose text-error text-[12px] font-bold border border-error/30"
                    >
                      {t('reopenBtn')}
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="bg-surface-container border border-outline rounded-lg p-3.5">
            <h4 className="text-[13px] font-bold text-on-surface mb-3">{t('complaintTimeline')}</h4>
            <div className="space-y-3">
              {stages.map((st, idx) => (
                <div key={st.key} className="flex items-start gap-3">
                  <div className="flex flex-col items-center">
                    <div
                      className={`w-6 h-6 rounded-full flex items-center justify-center text-[13px] ${
                        st.done ? 'bg-primary text-on-primary' : 'bg-surface border border-outline-variant text-muted'
                      }`}
                    >
                      {st.done ? '✓' : idx + 1}
                    </div>
                    {idx < stages.length - 1 && (
                      <div className={`w-0.5 h-6 ${st.done ? 'bg-primary' : 'bg-outline'}`} />
                    )}
                  </div>
                  <div className="pt-0.5">
                    <div className={`text-[13px] font-semibold ${st.done ? 'text-on-surface' : 'text-muted'}`}>
                      {lang === 'mr' ? st.mr : st.en}
                    </div>
                    {st.note && <div className="text-[11.5px] text-on-surface-variant">{st.note}</div>}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-surface-container border border-outline rounded-lg p-3.5 flex items-center justify-between gap-2">
            <div>
              <div className="text-[11px] text-muted">{t('relatedDept')}</div>
              <div className="text-[13.5px] font-bold text-on-surface">{complaint.assigned_department}</div>
            </div>
            <a
              href={`tel:${helplinePhone}`}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-primary-container text-primary text-[12px] font-semibold"
            >
              <span className="material-symbols-outlined text-[16px]">call</span>
              {t('callDept')}
            </a>
          </div>

          <div className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2">
            <h4 className="text-[13px] font-bold text-on-surface">{t('giveFeedback')}</h4>
            {feedbackSaved || complaint.citizen_rating ? (
              <div className="text-[13px] text-success font-semibold">
                ★ {complaint.citizen_rating || rating}/5 — {complaint.citizen_feedback || (lang === 'mr' ? 'अभिप्राय नोंदवला!' : 'Feedback saved!')}
              </div>
            ) : (
              <>
                <div className="flex items-center gap-1">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <button
                      key={star}
                      type="button"
                      onClick={() => setRating(star)}
                      className={`text-[22px] ${star <= rating ? 'text-tile-amber-accent' : 'text-outline-variant'}`}
                    >
                      ★
                    </button>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={feedback}
                    onChange={(e) => setFeedback(e.target.value)}
                    placeholder={lang === 'mr' ? 'तुमचा अनुभव लिहा...' : 'Write short feedback...'}
                    className="flex-1 rounded-md border-outline text-[13px]"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      setActionError('');
                      void Promise.resolve(onSubmitFeedback(complaint.id, rating, feedback))
                        .then(() => setFeedbackSaved(true))
                        .catch(() =>
                          setActionError(
                            lang === 'mr' ? 'अभिप्राय जतन करता आला नाही.' : 'Could not save feedback. Please try again.'
                          )
                        );
                    }}
                    className="px-3 py-1.5 rounded-md bg-primary text-on-primary text-[12px] font-semibold"
                  >
                    {t('submit')}
                  </button>
                </div>
                {actionError && <div className="text-[12px] font-semibold text-error">{actionError}</div>}
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
