import React, { useEffect, useRef, useState } from 'react';
import { AppShell } from './components/AppShell';
import { GramMitraDrawer } from './components/GramMitraDrawer';
import { VoiceComplaintModal } from './components/VoiceComplaintModal';
import { LanguageProvider, useLanguage } from './context/LanguageContext';
import { AuthPage } from './pages/AuthPage';
import { ComplaintsPage } from './pages/ComplaintsPage';
import { DocSigningPage } from './pages/DocSigningPage';
import { EmergencyPage } from './pages/EmergencyPage';
import { HomePage } from './pages/HomePage';
import { ProfilePage } from './pages/ProfilePage';
import { SchemesPage } from './pages/SchemesPage';
import {
  CertificatesPage,
  GramSabhaPage,
  NoticesPage,
  WastePage,
  WorksFinancePage,
} from './pages/SecondaryPages';
import { ServicesPage } from './pages/ServicesPage';
import { TaxPaymentPage, VerifyPage } from './pages/VerifyAndTaxPages';
import {
  getCachedVillageSnapshot,
  getCitizenProfile,
  getSavedCitizenAccount,
  loadVillageSnapshot,
  saveCitizenAccount,
  type VillageSnapshot,
} from './services/dataService';
import { isSupabaseConfigured, supabase } from './services/supabaseClient';
import type { AppRoute, CitizenAccount } from './types/database';

const VillagerAppInner: React.FC = () => {
  const { lang } = useLanguage();
  const [authUser, setAuthUser] = useState<CitizenAccount | null>(() => getSavedCitizenAccount());
  const initialWorkMatch =
    typeof window !== 'undefined' ? window.location.hash.match(/#work=([^&]+)/) : null;
  const initialVerifyMatch =
    typeof window !== 'undefined' ? window.location.hash.match(/#verify=([^&]+)/) : null;
  const [route, setRoute] = useState<AppRoute>(
    initialVerifyMatch ? 'verify' : initialWorkMatch ? 'works' : 'home'
  );
  const [qrWorkId, setQrWorkId] = useState<string | null>(
    initialWorkMatch ? decodeURIComponent(initialWorkMatch[1]) : null
  );
  const [verifyToken, setVerifyToken] = useState<string | null>(
    initialVerifyMatch ? decodeURIComponent(initialVerifyMatch[1]) : null
  );
  const [searchSeed, setSearchSeed] = useState('');
  const [mitraOpen, setMitraOpen] = useState(false);
  const [voiceModalOpen, setVoiceModalOpen] = useState(false);
  const [snapshot, setSnapshot] = useState<VillageSnapshot | null>(() => getCachedVillageSnapshot());
  const lastSigRef = useRef('');
  const inFlightRef = useRef(false);

  useEffect(() => {
    const onHashChange = () => {
      const vm = window.location.hash.match(/#verify=([^&]+)/);
      if (vm) {
        setVerifyToken(decodeURIComponent(vm[1]));
        setRoute('verify');
        return;
      }
      const m = window.location.hash.match(/#work=([^&]+)/);
      if (m) {
        setQrWorkId(decodeURIComponent(m[1]));
        setRoute('works');
      }
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  useEffect(() => {
    const applyIfChanged = (next: VillageSnapshot) => {
      const sig = JSON.stringify({
        v: [next.village?.village_name_en, next.village?.village_name_mr, next.village?.helpline_phone],
        c: next.complaints.map((x) => [
          x.id,
          x.status,
          x.updated_at,
          x.citizen_rating,
          x.citizen_verified,
          x.after_photo_urls?.length || 0,
        ]),
        w: next.works.map((x) => [x.id, x.progress_percent, x.status, x.verified_votes, x.flagged_votes]),
        n: next.notices.map((x) => [x.id, x.updated_at]),
        s: next.schemes.map((x) => [x.id, x.is_active, x.updated_at]),
        cert: next.certificates.map((x) => [x.id, x.status, Boolean(x.issued_pdf_data_url), x.updated_at]),
        f: next.finance.map((x) => [x.id, x.amount]),
        sb: next.sabha.map((x) => [x.id, x.is_past, x.updated_at]),
        ws: next.waste.map((x) => [x.id, x.status, x.updated_at]),
        ut: (next.utilities || []).map((x) => [x.id, x.status, x.updated_at]),
        emg: (next.emergency_services || []).map((x) => [x.id, x.contact_number, x.is_active]),
        sig: (next.sign_requests || []).map((x) => [x.id, x.status, Boolean(x.signed_doc_data_url), x.updated_at]),
        tax: (next.tax_assessments || []).map((x) => [x.id, x.status, x.utr_ref, x.receipt_no, Boolean(x.receipt_pdf_data_url)]),
        m: next.connectionMode,
      });
      if (sig !== lastSigRef.current) {
        lastSigRef.current = sig;
        setSnapshot(next);
      }
    };

    const refreshSnapshot = async () => {
      if (inFlightRef.current) return;
      inFlightRef.current = true;
      try {
        const next = await loadVillageSnapshot();
        applyIfChanged(next);
      } finally {
        inFlightRef.current = false;
      }
    };

    let debounceTimer: number | undefined;
    const scheduleRefresh = () => {
      if (debounceTimer) window.clearTimeout(debounceTimer);
      debounceTimer = window.setTimeout(() => {
        void refreshSnapshot();
      }, 250);
    };

    void refreshSnapshot();

    // Smooth 3.5s non-overlapping live sync across Web, Android APK & Local Bridge
    const pollTimer = window.setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      void refreshSnapshot();
    }, 3500);

    const onVisible = () => {
      if (typeof document !== 'undefined' && !document.hidden) {
        void refreshSnapshot();
      }
    };
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', onVisible);
    }

    const channel =
      isSupabaseConfigured && supabase
        ? supabase
            .channel('mazi-gp-villager-sync')
            .on('postgres_changes', { event: '*', schema: 'public', table: 'village_profile' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'complaints' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'notices' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'works' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'schemes' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'certificate_applications' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'document_sign_requests' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'tax_assessments' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'financial_transactions' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'gram_sabha_meetings' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'waste_schedules' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'emergency_services' }, scheduleRefresh)
            .on('postgres_changes', { event: '*', schema: 'public', table: 'utility_status' }, scheduleRefresh)
            .subscribe()
        : null;

    return () => {
      window.clearInterval(pollTimer);
      if (debounceTimer) window.clearTimeout(debounceTimer);
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', onVisible);
      }
      if (channel && supabase) {
        void supabase.removeChannel(channel);
      }
    };
  }, []);

  if (!snapshot) {
    return (
      <div className="min-h-screen bg-surface flex items-center justify-center text-[14px] text-on-surface-variant">
        {lang === 'mr' ? 'माझी ग्रामपंचायत लोड होत आहे...' : 'Loading Mazi Grampanchayat...'}
      </div>
    );
  }

  const villageName = lang === 'mr' ? snapshot.village.village_name_mr : snapshot.village.village_name_en;

  // Public QR Verification works directly without blocking login
  if (!authUser && route === 'verify') {
    return (
      <div className="min-h-screen bg-surface pb-10">
        <VerifyPage
          initialToken={verifyToken}
          onBack={() => {
            if (typeof window !== 'undefined') window.location.hash = '';
            setVerifyToken(null);
            setRoute('home');
          }}
        />
      </div>
    );
  }

  if (!authUser) {
    const talDist =
      lang === 'mr'
        ? `ता. ${snapshot.village.taluka_mr}, जि. ${snapshot.village.district_mr}`
        : `Tal. ${snapshot.village.taluka_en}, Dist. ${snapshot.village.district_en}`;
    return (
      <AuthPage
        villageName={villageName}
        talukaDistrict={talDist}
        helplinePhone={snapshot.village.helpline_phone}
        stats={{
          schemesCount: snapshot.schemes.length,
          worksCount: snapshot.works.length,
          noticesCount: snapshot.notices.length,
          emergencyCount: (snapshot.emergency_services || []).length,
        }}
        onAuthenticated={(user) => {
          saveCitizenAccount(user);
          setAuthUser(user);
          if (!initialWorkMatch) setRoute('home');
        }}
      />
    );
  }

  const citizenPhone = getCitizenProfile().phone.replace(/\D/g, '').slice(-10);
  const myComplaintsCount = snapshot.complaints.filter((c) =>
    c.citizen_phone.replace(/\D/g, '').endsWith(citizenPhone)
  ).length;
  const myCertsCount = snapshot.certificates.filter((c) =>
    c.applicant_phone.replace(/\D/g, '').endsWith(citizenPhone)
  ).length;

  const handleHomeSearch = (query: string) => {
    const q = query.trim().toLowerCase();
    if (!q) return;
    if (/scheme|yojana|योजना|farmer|शेतकरी|घरकुल|solar/.test(q)) {
      setRoute('schemes');
      return;
    }
    if (/work|fund|काम|निधी|road|रस्ता/.test(q)) {
      setRoute('works');
      return;
    }
    if (/cert|दाखला|birth|जन्म/.test(q)) {
      setRoute('certificates');
      return;
    }
    setSearchSeed(query);
    setRoute('complaints');
  };

  return (
    <AppShell
      route={route}
      onNavigate={(r) => {
        setRoute(r);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }}
      unreadNoticesCount={snapshot.notices.length}
      villageName={villageName}
      onOpenGramMitra={() => setMitraOpen(true)}
    >
      {route === 'home' && (
        <HomePage
          snapshot={snapshot}
          onNavigate={setRoute}
          onSearchSubmit={handleHomeSearch}
          onOpenVoiceReport={() => setVoiceModalOpen(true)}
        />
      )}
      {route === 'services' && (
        <ServicesPage helplinePhone={snapshot.village.helpline_phone} onNavigate={setRoute} />
      )}
      {route === 'complaints' && (
        <ComplaintsPage
          complaints={snapshot.complaints}
          initialSearch={searchSeed}
          onComplaintAdded={(c) =>
            setSnapshot((prev) => (prev ? { ...prev, complaints: [c, ...prev.complaints] } : prev))
          }
          onComplaintsUpdated={(list) =>
            setSnapshot((prev) => (prev ? { ...prev, complaints: list } : prev))
          }
        />
      )}
      {route === 'schemes' && <SchemesPage schemes={snapshot.schemes} />}
      {route === 'works' && (
        <WorksFinancePage
          works={snapshot.works}
          finance={snapshot.finance}
          initialWorkId={qrWorkId}
          onWorksUpdated={(list) => setSnapshot((prev) => (prev ? { ...prev, works: list } : prev))}
        />
      )}
      {route === 'certificates' && (
        <CertificatesPage
          certificates={snapshot.certificates}
          onCertificateCreated={(cert) =>
            setSnapshot((prev) => (prev ? { ...prev, certificates: [cert, ...prev.certificates] } : prev))
          }
        />
      )}
      {route === 'emergency' && <EmergencyPage services={snapshot.emergency_services || []} />}
      {route === 'signing' && (
        <DocSigningPage
          requests={snapshot.sign_requests || []}
          onCreated={(req) =>
            setSnapshot((prev) =>
              prev ? { ...prev, sign_requests: [req, ...(prev.sign_requests || [])] } : prev
            )
          }
        />
      )}
      {route === 'notices' && <NoticesPage notices={snapshot.notices} />}
      {route === 'sabha' && <GramSabhaPage meetings={snapshot.sabha} />}
      {route === 'waste' && <WastePage schedules={snapshot.waste} />}
      {route === 'tax' && (
        <TaxPaymentPage
          assessments={snapshot.tax_assessments || []}
          officeUpiId={snapshot.office_upi_id || 'grampanchayat.awasari@sbi'}
          villageName={villageName}
          onUpdated={(updated) =>
            setSnapshot((prev) =>
              prev
                ? {
                    ...prev,
                    tax_assessments: (prev.tax_assessments || []).map((t) =>
                      t.id === updated.id ? updated : t
                    ),
                  }
                : prev
            )
          }
          onVerifyReceipt={(tok) => {
            setVerifyToken(tok);
            setRoute('verify');
          }}
        />
      )}
      {route === 'verify' && <VerifyPage initialToken={verifyToken} />}
      {route === 'profile' && (
        <ProfilePage
          myComplaintsCount={myComplaintsCount}
          myCertificatesCount={myCertsCount}
          certificates={snapshot.certificates}
          signRequests={snapshot.sign_requests}
          taxAssessments={snapshot.tax_assessments}
          connectionMode={snapshot.connectionMode}
          loggedInUser={authUser}
          onLogout={() => {
            saveCitizenAccount(null);
            setAuthUser(null);
          }}
          onVerifyToken={(tok) => {
            setVerifyToken(tok);
            setRoute('verify');
          }}
        />
      )}

      <GramMitraDrawer open={mitraOpen} onClose={() => setMitraOpen(false)} snapshot={snapshot} />
      <VoiceComplaintModal
        open={voiceModalOpen}
        onClose={() => setVoiceModalOpen(false)}
        onCreated={(c) => {
          setSnapshot((prev) => (prev ? { ...prev, complaints: [c, ...prev.complaints] } : prev));
          setRoute('complaints');
        }}
      />
    </AppShell>
  );
};

export const App: React.FC = () => (
  <LanguageProvider>
    <VillagerAppInner />
  </LanguageProvider>
);

export default App;
