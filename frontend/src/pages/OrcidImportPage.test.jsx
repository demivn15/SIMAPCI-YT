/**
 * Importar desde ORCID (HU12, CA34 y CA37): validar el ORCID iD, listar las obras, elegir la línea
 * de cada una, importar con el profesor como autor y contar las que se omitieron.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import OrcidImportPage from './OrcidImportPage';

vi.mock('../services/api', () => ({ api: { get: vi.fn(), post: vi.fn() } }));
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ user: { name: 'Ana Morales', role: 'professor' } }) }));

const OBRAS = [
  { put_code: '101', title: 'Aprendizaje profundo en Ecuador', year: 2024, doi: '10.1000/a', venue: 'Revista A', work_type: 'journal-article' },
  { put_code: '102', title: 'Métodos numéricos', year: 2022, doi: null, venue: null, work_type: 'book-chapter' },
  { put_code: '103', title: 'Obra sin año', year: null, doi: null, venue: null, work_type: 'other' },
];

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <OrcidImportPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

async function buscar(user, texto = 'https://orcid.org/0000-0002-1825-0097') {
  await user.type(screen.getByLabelText('Tu ORCID iD'), texto);
  await user.click(screen.getByRole('button', { name: 'Buscar obras' }));
}

describe('OrcidImportPage', () => {
  beforeEach(() => {
    api.get.mockReset();
    api.post.mockReset();
  });

  it('CP-01: un ORCID iD mal escrito se corrige antes de consultar', async () => {
    const user = renderPage();
    await buscar(user, '1234');
    expect(screen.getByText(/Escribe tu ORCID iD con la forma/)).toBeInTheDocument();
    expect(api.get).not.toHaveBeenCalled();
  });

  it('CP-02: lista las obras; la que no tiene año no se puede elegir', async () => {
    api.get.mockResolvedValue({ data: OBRAS });
    const user = renderPage();
    await buscar(user);
    expect(api.get).toHaveBeenCalledWith('/integrations/orcid/0000-0002-1825-0097/works');
    expect(await screen.findByLabelText('Aprendizaje profundo en Ecuador')).toBeChecked();
    expect(screen.getByLabelText('Obra sin año')).toBeDisabled();
    expect(screen.getByText('Sin año en ORCID: regístrala a mano')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Importar 2 obras' })).toBeDisabled(); // falta la línea
  });

  it('CP-03: importa las elegidas con su línea y el profesor como autor, y cuenta las omitidas', async () => {
    api.get.mockResolvedValue({ data: OBRAS });
    api.post.mockResolvedValue({ data: [{ id: 'n1' }] }); // una ya estaba registrada
    const user = renderPage();
    await buscar(user);
    await screen.findByLabelText('Métodos numéricos');
    await user.selectOptions(screen.getByLabelText('Línea de investigación para todas'), 'Ciencia de datos');
    await user.selectOptions(
      screen.getByLabelText('Línea de investigación de «Métodos numéricos»'),
      'Computación científica',
    );
    await user.click(screen.getByRole('button', { name: 'Importar 2 obras' }));

    expect(api.post).toHaveBeenCalledWith('/products/orcid-import', [
      { external_id: '101', title: 'Aprendizaje profundo en Ecuador', authors: ['Ana Morales'], year: 2024,
        research_line: 'Ciencia de datos', doi: '10.1000/a', venue: 'Revista A' },
      { external_id: '102', title: 'Métodos numéricos', authors: ['Ana Morales'], year: 2022,
        research_line: 'Computación científica', doi: null, venue: null },
    ]);
    expect(await screen.findByText(/Se importó 1 obra\. 1 ya estaba registrada y se omitió\./)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Ver mis envíos' })).toHaveAttribute('href', '/mis-envios');
  });

  it('CP-04: quitar una obra de la selección no la envía', async () => {
    api.get.mockResolvedValue({ data: OBRAS });
    api.post.mockResolvedValue({ data: [{ id: 'n1' }] });
    const user = renderPage();
    await buscar(user);
    await user.click(await screen.findByLabelText('Métodos numéricos'));
    await user.selectOptions(screen.getByLabelText('Línea de investigación para todas'), 'Ciencia de datos');
    await user.click(screen.getByRole('button', { name: 'Importar 1 obra' }));
    expect(api.post.mock.calls[0][1].map((item) => item.external_id)).toEqual(['101']);
  });

  it('CP-05: perfil inexistente y servicio caído tienen su mensaje', async () => {
    api.get.mockRejectedValueOnce(Object.assign(new Error('404'), { response: { status: 404 } }));
    const user = renderPage();
    await buscar(user);
    expect(await screen.findByText('No existe un perfil ORCID con ese identificador.')).toBeInTheDocument();

    api.get.mockRejectedValueOnce(Object.assign(new Error('503'), { response: { status: 503 } }));
    await user.click(screen.getByRole('button', { name: 'Buscar obras' }));
    expect(await screen.findByText(/El servicio de ORCID no responde/)).toBeInTheDocument();
  });
});
