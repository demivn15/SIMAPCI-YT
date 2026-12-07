/**
 * Cambiar la línea de investigación de una obra publicada desde su detalle (pedido del cliente).
 * El backend se simula; la sesión se simula con la caché ['authUser'] que llena AuthProvider.
 */
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import PublicProductPage from '../../pages/PublicProductPage';
import { getPublicProduct, getResearchLinePermission, updateResearchLine } from '../../services/catalogService';

vi.mock('../../services/catalogService', () => ({
  getPublicProduct: vi.fn(),
  getResearchLinePermission: vi.fn(),
  updateResearchLine: vi.fn(),
}));

const OBRA = {
  id: 'obra-1',
  type: 'publicacion',
  work_type: 'articulo',
  title: 'Modelos de epidemias en Imbabura',
  authors: ['Hubert Farnsworth'],
  year: 2021,
  research_line: 'Por clasificar',
  source: 'orcid',
};

function renderizar(usuario = { role: 'professor', name: 'Hubert Farnsworth' }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  if (usuario) client.setQueryData(['authUser'], usuario);
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/produccion/obra-1']}>
        <Routes>
          <Route path="/produccion/:productId" element={<PublicProductPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return user;
}

beforeEach(() => {
  vi.mocked(getPublicProduct).mockReset().mockResolvedValue(OBRA);
  vi.mocked(getResearchLinePermission).mockReset().mockResolvedValue({ editable: true, research_line: 'Por clasificar' });
  vi.mocked(updateResearchLine).mockReset();
});

describe('Cambiar la línea de una obra publicada', () => {
  it('un autor escribe una línea «Otra» y la ve actualizada', async () => {
    vi.mocked(updateResearchLine).mockResolvedValue({ ...OBRA, research_line: 'Epidemiología matemática' });
    const user = renderizar();

    await user.click(await screen.findByRole('button', { name: /Cambiar línea/ }));
    await user.selectOptions(screen.getByLabelText('Nueva línea de investigación'), 'Otra (escribir)');
    await user.click(screen.getByRole('button', { name: 'Guardar línea' }));
    expect(await screen.findByText('Escribe la línea de investigación.')).toBeInTheDocument();
    expect(updateResearchLine).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText('Escribe la otra línea'), 'Epidemiología matemática');
    await user.click(screen.getByRole('button', { name: 'Guardar línea' }));

    await waitFor(() =>
      expect(updateResearchLine).toHaveBeenCalledWith('obra-1', {
        researchLine: 'Otra',
        researchLineOther: 'Epidemiología matemática',
      }),
    );
    expect(await screen.findByText('Línea actualizada.')).toBeInTheDocument();
    expect(screen.getByText('Epidemiología matemática')).toBeInTheDocument();
  });

  it('puede elegir una línea oficial', async () => {
    vi.mocked(updateResearchLine).mockResolvedValue({ ...OBRA, research_line: 'Ciencia de datos' });
    const user = renderizar();

    await user.click(await screen.findByRole('button', { name: /Cambiar línea/ }));
    await user.selectOptions(screen.getByLabelText('Nueva línea de investigación'), 'Ciencia de datos');
    await user.click(screen.getByRole('button', { name: 'Guardar línea' }));

    await waitFor(() =>
      expect(updateResearchLine).toHaveBeenCalledWith('obra-1', { researchLine: 'Ciencia de datos', researchLineOther: '' }),
    );
  });

  it('si el backend no lo permite, avisa y no cambia la línea', async () => {
    vi.mocked(updateResearchLine).mockRejectedValue(Object.assign(new Error('403'), { response: { status: 403 } }));
    const user = renderizar();

    await user.click(await screen.findByRole('button', { name: /Cambiar línea/ }));
    await user.selectOptions(screen.getByLabelText('Nueva línea de investigación'), 'Ciencia de datos');
    await user.click(screen.getByRole('button', { name: 'Guardar línea' }));

    expect(await screen.findByText('Solo un autor de la obra o el Revisor puede cambiar su línea.')).toBeInTheDocument();
  });

  it('quien no es autor no ve la opción', async () => {
    vi.mocked(getResearchLinePermission).mockResolvedValue({ editable: false, research_line: 'Por clasificar' });
    renderizar();

    expect(await screen.findByText('Por clasificar')).toBeInTheDocument();
    await waitFor(() => expect(getResearchLinePermission).toHaveBeenCalled());
    expect(screen.queryByRole('button', { name: /Cambiar línea/ })).not.toBeInTheDocument();
  });

  it('sin sesión no se consulta el permiso ni aparece la opción', async () => {
    renderizar(null);

    expect(await screen.findByText('Por clasificar')).toBeInTheDocument();
    expect(getResearchLinePermission).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: /Cambiar línea/ })).not.toBeInTheDocument();
  });
});
