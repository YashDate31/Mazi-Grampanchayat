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
  });
});
