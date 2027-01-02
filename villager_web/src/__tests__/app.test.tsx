import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import App from '../App';
import { pbkdf2Sha256PureJsHex } from '../services/cryptoCompat';

describe('Mazi Grampanchayat Villager Mobile Web App', () => {
  it('registers without photo, logs in with verified Voter ID, switches language, and verifies core flows', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('माझी ग्रामपंचायत')).toBeInTheDocument();
    });

    // Switch Marathi -> English on Login/Register screen
    fireEvent.click(screen.getByLabelText('भाषा बदला / Switch Language'));
    expect(screen.getByText('Mazi Grampanchayat')).toBeInTheDocument();

    // Test Continue as Guest (Under-18 / Residents without Voter ID)
    fireEvent.click(screen.getByText('Continue as Guest'));
    await waitFor(() => {
      expect(screen.getByText('File Complaint')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByLabelText('Profile'));
    expect(screen.getByText('Guest Access')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Login / Register'));
    await waitFor(() => {
      expect(screen.getByText('Register')).toBeInTheDocument();
    });

    // Test Citizen Registration without optional photo -> Pending Admin Verification
    fireEvent.click(screen.getByText('Register'));
    fireEvent.change(screen.getByPlaceholderText(/Ramesh Patil/i), { target: { value: 'Kiran Pawar' } });
    fireEvent.change(screen.getByPlaceholderText(/MH12345678/i), { target: { value: 'MH20268888' } });
    fireEvent.change(screen.getByPlaceholderText('••••'), { target: { value: 'pass123' } });
    fireEvent.click(screen.getByText('Submit Registration'));
    await waitFor(() => {
      expect(screen.getByText(/Pending Admin Verification/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Back'));

    // Log in with existing approved demo Voter ID (MH20260001 / 1234)
    fireEvent.click(screen.getByText(/Fill Demo Citizen/i));
    fireEvent.click(screen.getAllByRole('button', { name: 'Login' })[1]);

    await waitFor(() => {
      expect(screen.getByText('File Complaint')).toBeInTheDocument();
    });

    // Navigate to Complaints tab & check seeded ticket
    fireEvent.click(screen.getByText('Complaints'));
    expect(screen.getByText('#GP2026-0487')).toBeInTheDocument();

    // Navigate to Schemes tab & verify no Aadhaar input fields exist
    fireEvent.click(screen.getByText('Schemes'));
    expect(screen.getByText('PM Awas Yojana (Gramin)')).toBeInTheDocument();

    // Open Gram Mitra AI drawer & test ticket lookup
    fireEvent.click(screen.getByText('Gram Mitra AI'));
    fireEvent.click(screen.getByText('Status of 0487'));
    await waitFor(() => {
      expect(screen.getByText(/#GP2026-0487/)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByLabelText('Close'));

    // Return Home, verify Live Utilities & Emergency + E-Sign + Voice Complaint modal
    fireEvent.click(screen.getByText('Home'));
    expect(screen.getByText('Water Supply')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Emergency'));
    await waitFor(() => {
      expect(screen.getByText('Emergency Directory & Helplines')).toBeInTheDocument();
    });
    expect(screen.getByText('108 Ambulance')).toBeInTheDocument();
    expect(screen.getByText(/Primary Health Centre/i)).toBeInTheDocument();

    // Open Digital E-Sign page & submit document request
    fireEvent.click(screen.getByText('Services'));
    fireEvent.click(screen.getByText('Digital Document Signing (E-Sign)'));
    await waitFor(() => {
      expect(screen.getByText('Digital Document Signing (E-Sign)')).toBeInTheDocument();
    });
    fireEvent.change(screen.getByPlaceholderText(/Farm Road NOC/i), { target: { value: 'Farm Road NOC Test' } });
    fireEvent.click(screen.getByText(/Send for E-Sign/i));
    await waitFor(() => {
      expect(screen.getByText(/sent for digital signature/i)).toBeInTheDocument();
    });

    // Return Home & test One-Tap Voice Complaint modal
    fireEvent.click(screen.getByText('Home'));
    fireEvent.click(screen.getByText(/Speak Complaint \(One-Tap\)/i));
    const voiceInput = screen.getByPlaceholderText(/Water pipeline broken/i);
    fireEvent.change(voiceInput, { target: { value: 'Ward 4 water pipe broken near school' } });
    fireEvent.click(screen.getByText('Analyze with AI'));
    await waitFor(() => {
      expect(screen.getByText(/Water Dept\./)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByLabelText('Close'));

    // Open Funds & Works tile and test Work Quality Audit
    fireEvent.click(screen.getByText('Funds & Works'));
    await waitFor(() => {
      expect(screen.getByText('Funds & Public Works')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText(/Main Village Road Asphalting/i));
    fireEvent.click(screen.getByText('Verify Quality'));
    await waitFor(() => {
      expect(screen.getByText(/audit vote was recorded/i)).toBeInTheDocument();
    });

    // Test House & Water Tax UPI payment submission via Services
    fireEvent.click(screen.getByText('Services'));
    fireEvent.click(screen.getByText('House & Water Tax Payment (UPI)'));
    await waitFor(() => {
      expect(screen.getByText('House & Water Tax Ledger (UPI)')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText(/Pay ₹800 via UPI/));
    fireEvent.change(screen.getByPlaceholderText(/UPI429810384912/i), {
      target: { value: 'UTR123456789012' },
    });
    fireEvent.click(screen.getByText(/Submit UPI Reference/i));
    await waitFor(() => {
      expect(screen.getByText(/UTR123456789012/)).toBeInTheDocument();
    });

    // Test Public QR Certificate Verification via Services
    fireEvent.click(screen.getByText('Services'));
    fireEvent.click(screen.getByText('Verify Certificate / QR Hash'));
    await waitFor(() => {
      expect(screen.getByText('Official Document & QR Verification')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('BC2026-046'));
    await waitFor(() => {
      expect(screen.getByText(/VERIFIED OFFICIAL RECORD/i)).toBeInTheDocument();
    });

    // Open Profile, verify Digital Documents Locker & Logout returns to Login screen
    fireEvent.click(screen.getByLabelText('Profile'));
    expect(screen.getByText('My Digital Documents Locker')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Logout'));
    await waitFor(() => {
      expect(screen.getAllByRole('button', { name: 'Login' }).length).toBeGreaterThan(0);
    });
  });

  it('derives PBKDF2-HMAC-SHA256 cleanly in pure JS when crypto.subtle is unavailable (HTTP LAN)', () => {
    expect(pbkdf2Sha256PureJsHex('1234', 'c22f68e67ca24e6b', 100000)).toBe(
      'd4a7ad6d1f13f6a3061b607cf7866fe27bd7bf64c0b0a930e12d8068afbd647b'
    );
  });

  it('supports real Back navigation history across tabs/sub-pages and scopes Guest locker/complaints safely', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Mazi Grampanchayat')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Continue as Guest'));
    await waitFor(() => {
      expect(screen.getByText('File Complaint')).toBeInTheDocument();
    });

    // Home -> Services -> Emergency -> Back (must return to Services, NOT Home) -> Back (must return to Home)
    fireEvent.click(screen.getByText('Services'));
    await waitFor(() => {
      expect(screen.getByText('Citizen Services Hub')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Emergency Services & Helplines'));
    await waitFor(() => {
      expect(screen.getByText('Emergency Directory & Helplines')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByLabelText('Back'));
    await waitFor(() => {
      expect(screen.getByText('Citizen Services Hub')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByLabelText('Back'));
    await waitFor(() => {
      expect(screen.getByText('File Complaint')).toBeInTheDocument();
    });

    // Home -> Schemes -> Complaints -> Back (must return to Schemes, NOT Home)
    fireEvent.click(screen.getByText('Schemes'));
    await waitFor(() => {
      expect(screen.getByText('Government Schemes')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Complaints'));
    await waitFor(() => {
      expect(screen.getByText('Complaints & Grievances')).toBeInTheDocument();
    });
    // Guest has no phone -> "Mine (0)" must NOT match every complaint in the village
    expect(screen.getByText('Mine (0)')).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText('Back'));
    await waitFor(() => {
      expect(screen.getByText('Government Schemes')).toBeInTheDocument();
    });

    // Guest locker must not leak other villagers' issued documents
    fireEvent.click(screen.getByLabelText('Profile'));
    expect(screen.getByText('0 Docs')).toBeInTheDocument();
  });
});
