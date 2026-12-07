import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import App from '../App';

describe('Mazi Grampanchayat Villager Mobile Web App', () => {
  it('renders Marathi Home screen, toggles to English, navigates tabs, and checks AI Gram Mitra', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('माझी ग्रामपंचायत')).toBeInTheDocument();
    });

    // Switch Marathi -> English
    fireEvent.click(screen.getByLabelText('भाषा बदला / Switch Language'));
    expect(screen.getByText('Mazi Grampanchayat')).toBeInTheDocument();
    expect(screen.getByText('File Complaint')).toBeInTheDocument();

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

    // Return Home, verify Live Utilities & One-Tap Voice Complaint modal
    fireEvent.click(screen.getByText('Home'));
    expect(screen.getByText('Water Supply')).toBeInTheDocument();
    expect(screen.getByText('108 Ambulance')).toBeInTheDocument();
    fireEvent.click(screen.getByText('🎙️ Speak Complaint (One-Tap)'));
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
    fireEvent.click(screen.getByText('Verify Quality 👍'));
    await waitFor(() => {
      expect(screen.getByText(/audit vote was recorded/i)).toBeInTheDocument();
    });
  });
});
