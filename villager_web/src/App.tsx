import React, { useEffect, useRef, useState } from 'react';
import { AppShell } from './components/AppShell';
import { GramMitraDrawer } from './components/GramMitraDrawer';
import { LanguageProvider, useLanguage } from './context/LanguageContext';
import { ComplaintsPage } from './pages/ComplaintsPage';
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
import { getCitizenProfile, loadVillageSnapshot, type VillageSnapshot } from './services/dataService';
import { isSupabaseConfigured, supabase } from './services/supabaseClient';
import type { AppRoute } from './types/database';

const VillagerAppInner: React.FC = () => {
  const { lang } = useLanguage();
  const [route, setRoute] = useState<AppRoute>('home');
  const [searchSeed, setSearchSeed] = useState('');
  const [mitraOpen, setMitraOpen] = useState(false);
  const [snapshot, setSnapshot] = useState<VillageSnapshot | null>(null);
  const lastSigRef = useRef('');

  useEffect(() => {
    const applyIfChanged = (next: VillageSnapshot) => {
      const sig = JSON.stringify({
        c: next.complaints.map((x) => [x.id, x.status, x.updated_at, x.citizen_rating]),
        w: next.works.map((x) => [x.id, x.progress_percent, x.status]),
        n: next.notices.map((x) => x.id),
        s: next.schemes.map((x) => [x.id, x.is_active]),
        cert: next.certificates.map((x) => [x.id, x.status]),
        f: next.finance.length,
        sb: next.sabha.map((x) => [x.id, x.is_past]),
        ws: next.waste.map((x) => [x.id, x.status]),
        m: next.connectionMode,
      });
      if (sig !== lastSigRef.current) {
        lastSigRef.current = sig;
        setSnapshot(next);
      }
    };

    void loadVillageSnapshot().then(applyIfChanged);

    // Live polling against Local Bridge (every 2.5s) when not using Supabase Realtime
    const pollTimer = !isSupabaseConfigured
      ? window.setInterval(() => {
          void loadVillageSnapshot().then(applyIfChanged);
        }, 2500)
      : undefined;

    if (isSupabaseConfigured && supabase) {
      const channel = supabase
        .channel('mazi-gp-villager-sync')
        .on('postgres_changes', { event: '*', schema: 'public', table: 'complaints' }, () => {
          void loadVillageSnapshot().then(applyIfChanged);
        })
        .on('postgres_changes', { event: '*', schema: 'public', table: 'notices' }, () => {
          void loadVillageSnapshot().then(applyIfChanged);
        })
        .on('postgres_changes', { event: '*', schema: 'public', table: 'works' }, () => {
          void loadVillageSnapshot().then(applyIfChanged);
        })
        .on('postgres_changes', { event: '*', schema: 'public', table: 'schemes' }, () => {
          void loadVillageSnapshot().then(applyIfChanged);
        })
        .subscribe();

      return () => {
        void supabase?.removeChannel(channel);
      };
    }

    return () => {
      if (pollTimer) window.clearInterval(pollTimer);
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
        <HomePage snapshot={snapshot} onNavigate={setRoute} onSearchSubmit={handleHomeSearch} />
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
      {route === 'works' && <WorksFinancePage works={snapshot.works} finance={snapshot.finance} />}
      {route === 'certificates' && (
        <CertificatesPage
          certificates={snapshot.certificates}
          onCertificateCreated={(cert) =>
            setSnapshot((prev) => (prev ? { ...prev, certificates: [cert, ...prev.certificates] } : prev))
          }
        />
      )}
      {route === 'notices' && <NoticesPage notices={snapshot.notices} />}
      {route === 'sabha' && <GramSabhaPage meetings={snapshot.sabha} />}
      {route === 'waste' && <WastePage schedules={snapshot.waste} />}
      {route === 'profile' && (
        <ProfilePage
          myComplaintsCount={myComplaintsCount}
          myCertificatesCount={myCertsCount}
          connectionMode={snapshot.connectionMode}
        />
      )}

      <GramMitraDrawer open={mitraOpen} onClose={() => setMitraOpen(false)} snapshot={snapshot} />
    </AppShell>
  );
};

export const App: React.FC = () => (
  <LanguageProvider>
    <VillagerAppInner />
  </LanguageProvider>
);

export default App;
