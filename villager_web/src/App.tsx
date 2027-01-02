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
  const [navHistory, setNavHistory] = useState<AppRoute[]>([
    initialVerifyMatch ? 'verify' : initialWorkMatch ? 'works' : 'home',
  ]);
  const lastSigRef = useRef('');
  const inFlightRef = useRef(false);
  const navHistoryRef = useRef<AppRoute[]>(navHistory);
  navHistoryRef.current = navHistory;

  const navigate = (nextRoute: AppRoute, options?: { replace?: boolean; preserveHash?: boolean }) => {
    const current = navHistoryRef.current[navHistoryRef.current.length - 1];
    if (nextRoute === current && !options?.replace) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }
    const nextStack = options?.replace
      ? [...navHistoryRef.current.slice(0, -1), nextRoute]
      : [...navHistoryRef.current, nextRoute];
    navHistoryRef.current = nextStack;
    setNavHistory(nextStack);
    setRoute(nextRoute);
    if (typeof window !== 'undefined' && window.history?.pushState) {
      const hash = options?.preserveHash ? window.location.hash : '';
      const state = { maziRoute: nextRoute, depth: nextStack.length - 1 };
      if (options?.replace) {
        window.history.replaceState(state, '', hash || window.location.pathname + window.location.search);
      } else {
        window.history.pushState(state, '', hash || window.location.pathname + window.location.search);
      }
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const goBack = () => {
    const stack = navHistoryRef.current;
    if (stack.length > 1) {
      const nextStack = stack.slice(0, -1);
      const prevRoute = nextStack[nextStack.length - 1];
      navHistoryRef.current = nextStack;
      setNavHistory(nextStack);
      setRoute(prevRoute);
      if (typeof window !== 'undefined' && window.history?.replaceState) {
        window.history.replaceState(
          { maziRoute: prevRoute, depth: nextStack.length - 1 },
          '',
          window.location.pathname + window.location.search
        );
      }
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }
    if (route !== 'home') {
      const fallback: AppRoute = ['works', 'certificates', 'notices', 'sabha', 'waste', 'emergency', 'signing', 'tax', 'verify'].includes(route)
        ? 'services'
        : 'home';
      navigate(fallback, { replace: true });
    }
  };

  useEffect(() => {
    if (typeof window !== 'undefined' && window.history?.replaceState) {
      window.history.replaceState({ maziRoute: route, depth: 0 }, '');
    }
    const onPopState = (evt: PopStateEvent) => {
      const st = evt.state as { maziRoute?: AppRoute } | null;
      if (st?.maziRoute) {
        const stack = navHistoryRef.current;
        const idx = stack.lastIndexOf(st.maziRoute);
        const nextStack = idx >= 0 ? stack.slice(0, idx + 1) : [st.maziRoute];
        navHistoryRef.current = nextStack;
        setNavHistory(nextStack);
        setRoute(st.maziRoute);
        window.scrollTo({ top: 0, behavior: 'smooth' });
        return;
      }
      if (navHistoryRef.current.length > 1) {
        const nextStack = navHistoryRef.current.slice(0, -1);
        navHistoryRef.current = nextStack;
        setNavHistory(nextStack);
        setRoute(nextStack[nextStack.length - 1]);
      }
    };
    const onHashChange = () => {
      const vm = window.location.hash.match(/#verify=([^&]+)/);
      if (vm) {
        setVerifyToken(decodeURIComponent(vm[1]));
        navigate('verify', { preserveHash: true });
        return;
      }
      const m = window.location.hash.match(/#work=([^&]+)/);
      if (m) {
        setQrWorkId(decodeURIComponent(m[1]));
        navigate('works', { preserveHash: true });
      }
    };
    window.addEventListener('popstate', onPopState);
    window.addEventListener('hashchange', onHashChange);
    return () => {
      window.removeEventListener('popstate', onPopState);
      window.removeEventListener('hashchange', onHashChange);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
        n: next.notices.map((x) => [x.id, x.title_en, x.is_urgent]),
        s: next.schemes.map((x) => [x.id, x.is_active, x.name_en]),
        cert: next.certificates.map((x) => [x.id, x.status, Boolean(x.issued_pdf_data_url), x.remarks]),
        f: next.finance.map((x) => [x.id, x.amount]),
        sb: next.sabha.map((x) => [x.id, x.is_past, x.resolutions_summary]),
        ws: next.waste.map((x) => [x.id, x.status]),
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
          const startRoute: AppRoute = initialWorkMatch ? 'works' : 'home';
          navHistoryRef.current = [startRoute];
          setNavHistory([startRoute]);
          setRoute(startRoute);
        }}
      />
    );
  }

  const citizenPhone = getCitizenProfile().phone.replace(/\D/g, '').slice(-10);
  const matchesPhone = (raw: string) =>
    citizenPhone.length >= 10 && raw.replace(/\D/g, '').endsWith(citizenPhone);
  const myComplaintsCount = snapshot.complaints.filter((c) => matchesPhone(c.citizen_phone)).length;
  const myCertsCount = snapshot.certificates.filter((c) => matchesPhone(c.applicant_phone)).length;

  const handleHomeSearch = (query: string) => {
    const q = query.trim().toLowerCase();
    if (!q) return;
    if (/scheme|yojana|योजना|farmer|शेतकरी|घरकुल|solar/.test(q)) {
      navigate('schemes');
      return;
    }
    if (/work|fund|काम|निधी|road|रस्ता/.test(q)) {
      navigate('works');
      return;
    }
    if (/cert|दाखला|birth|जन्म/.test(q)) {
      navigate('certificates');
      return;
    }
    if (/tax|घरपट्टी|पाणीपट्टी|upi/.test(q)) {
      navigate('tax');
      return;
    }
    if (/emerg|hospital|police|fire|ambulance|रुग्णालय|पोलीस/.test(q)) {
      navigate('emergency');
      return;
    }
    setSearchSeed(query);
    navigate('complaints');
  };

  return (
    <AppShell
      route={route}
      onNavigate={(r) => navigate(r)}
      canGoBack={navHistory.length > 1}
      onBack={goBack}
      unreadNoticesCount={snapshot.notices.length}
      villageName={villageName}
      onOpenGramMitra={() => setMitraOpen(true)}
    >
      {route === 'home' && (
        <HomePage
          snapshot={snapshot}
          onNavigate={(r) => navigate(r)}
          onSearchSubmit={handleHomeSearch}
          onOpenVoiceReport={() => setVoiceModalOpen(true)}
        />
      )}
      {route === 'services' && (
        <ServicesPage helplinePhone={snapshot.village.helpline_phone} onNavigate={(r) => navigate(r)} />
      )}
      {route === 'complaints' && (
        <ComplaintsPage
          complaints={snapshot.complaints}
          initialSearch={searchSeed}
          helplinePhone={snapshot.village.helpline_phone}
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
            navigate('verify');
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
            setSearchSeed('');
            setVerifyToken(null);
            setQrWorkId(null);
            navHistoryRef.current = ['home'];
            setNavHistory(['home']);
            setRoute('home');
          }}
          onVerifyToken={(tok) => {
            setVerifyToken(tok);
            navigate('verify');
          }}
        />
      )}

      <GramMitraDrawer open={mitraOpen} onClose={() => setMitraOpen(false)} snapshot={snapshot} />
      <VoiceComplaintModal
        open={voiceModalOpen}
        onClose={() => setVoiceModalOpen(false)}
        onCreated={(c) => {
          setSnapshot((prev) => (prev ? { ...prev, complaints: [c, ...prev.complaints] } : prev));
          navigate('complaints');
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
