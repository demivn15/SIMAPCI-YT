/**
 * Detalle público y catálogo con los campos pedidos por el cliente (migración 0008): subtipo de
 * obra de relevancia, edición, tipo de investigación, afiliación, formato de proyecto y el
 * filtro «Otras líneas». El proyecto muestra los datos del formulario oficial de inicio de
 * proyectos (migración 0010).
 */
import { render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import PublicProductPage from './PublicProductPage';
import CatalogList from '../components/catalog/CatalogList';
import { getPublicProduct } from '../services/catalogService';
import { activeFilterChips, readCatalogParams } from '../utils/catalogFilters';

vi.mock('../services/catalogService', () => ({ getPublicProduct: vi.fn() }));

const OBRA = {
  id: 'obra-1',
  type: 'publicacion',
  work_type: 'capitulo_libro',
  title: 'Redes neuronales para cultivos andinos',
  authors: ['María García'],
  year: 2025,
  research_line: 'Bioinformática',
  research_type: 'aplicada',
  affiliation_type: 'yachay_y_otra',
  venue: 'Advances in Computing for Agriculture',
  publisher: 'Springer',
  issn: '2194-5357',
  volume: '12',
  issue: '3',
  pages: '101-118',
  doi: null,
  source: 'manual',
};
const PROYECTO = {
  id: 'proy-1',
  type: 'proyecto',
  title: 'Rutas de transporte en Imbabura',
  authors: ['Luis Torres'],
  year: 2024,
  research_line: 'Computación científica',
  project_code: 'ECMC-INV-2024-11',
  project_status: 'activo',
  principal_investigator: 'Luis Torres',
  end_year: 2026,
  funding_type: 'externo',
  funding_entity: 'SENESCYT',
  // Formulario oficial de inicio de proyectos (migración 0010)
  research_group: 'Data Science and Analytics – DataScienceYT',
  in_network: true,
  network_description: 'Red CEDIA',
  intercultural_approach: false,
  intercultural_description: null,
  cine_field: 'Ciencias computacionales',
  start_date: '2024-01-01',
  end_date: '2025-12-31',
  members: [
    { name: 'Luis Torres', role: 'Director', institution: 'Yachay Tech' },
    { name: 'Ana Morales', role: 'Colaborador externo', institution: null },
  ],
  source: 'manual',
};

function detalle(producto) {
  vi.mocked(getPublicProduct).mockResolvedValue(producto);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[`/produccion/${producto.id}`]}>
        <Routes>
          <Route path="/produccion/:productId" element={<PublicProductPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const valor = (etiqueta) => screen.getByText(etiqueta).closest('div').querySelector('dd');

describe('Detalle público', () => {
  it('muestra el subtipo, la edición, el tipo de investigación y la afiliación de una obra', async () => {
    detalle(OBRA);

    expect(await screen.findByText('Obra de relevancia')).toBeInTheDocument();
    expect(valor('Tipo de obra')).toHaveTextContent('Capítulo de libro');
    expect(valor('Casa editorial')).toHaveTextContent('Springer');
    expect(valor('Edición')).toHaveTextContent('Vol. 12, n.º 3, pp. 101-118');
    expect(valor('Tipo de investigación')).toHaveTextContent('Aplicada');
    expect(valor('Tipo de afiliación')).toHaveTextContent('Yachay Tech y otra institución');
    expect(valor('Línea de investigación')).toHaveTextContent('Bioinformática');
  });

  it('muestra el formato del proyecto', async () => {
    detalle(PROYECTO);

    expect(await screen.findByText('Proyecto de investigación')).toBeInTheDocument();
    expect(valor('Director del proyecto')).toHaveTextContent('Luis Torres');
    expect(valor('Periodo de ejecución')).toHaveTextContent('1 de enero de 2024 – 31 de diciembre de 2025 (24 meses)');
    expect(valor('Grupo de investigación')).toHaveTextContent('Data Science and Analytics – DataScienceYT');
    expect(valor('Campo detallado (CINE)')).toHaveTextContent('Ciencias computacionales');
    expect(valor('Asociado a una red')).toHaveTextContent('Sí: Red CEDIA');
    expect(valor('Enfoque intercultural')).toHaveTextContent('No');
    expect(valor('Financiamiento')).toHaveTextContent('Externo · SENESCYT');
    const integrantes = within(valor('Integrantes del proyecto')).getAllByRole('listitem');
    expect(integrantes.map((item) => item.textContent)).toEqual([
      'Luis Torres · Director · Yachay Tech',
      'Ana Morales · Colaborador externo',
    ]);
    // Con fecha de fin, el año de fin no se repite.
    expect(screen.queryByText('Fin previsto')).not.toBeInTheDocument();
    expect(screen.queryByText('Tipo de obra')).not.toBeInTheDocument();
  });

  it('un proyecto registrado antes del formulario muestra lo que tiene', async () => {
    const anterior = { ...PROYECTO, start_date: null, end_date: null, members: null, in_network: null,
                       research_group: null, cine_field: null, intercultural_approach: null };
    detalle(anterior);

    expect(await screen.findByText('Proyecto de investigación')).toBeInTheDocument();
    expect(valor('Fin previsto')).toHaveTextContent('2026');
    for (const etiqueta of ['Periodo de ejecución', 'Grupo de investigación', 'Asociado a una red', 'Integrantes del proyecto']) {
      expect(screen.queryByText(etiqueta)).not.toBeInTheDocument();
    }
  });
});

describe('Catálogo', () => {
  it('la ficha de una obra muestra su subtipo junto a la revista', () => {
    render(
      <MemoryRouter>
        <CatalogList products={[OBRA]} />
      </MemoryRouter>,
    );

    const ficha = screen.getByRole('listitem');
    expect(within(ficha).getByText('Capítulo de libro')).toBeInTheDocument();
    expect(within(ficha).getByText('Advances in Computing for Agriculture')).toBeInTheDocument();
  });

  it('el filtro «Otras líneas» se lee de la URL y tiene su etiqueta', () => {
    const { filters } = readCatalogParams(new URLSearchParams('research_line=Otra'));

    expect(filters.research_line).toBe('Otra');
    expect(activeFilterChips(filters).map((chip) => chip.label)).toEqual(['Línea: Otras líneas']);
  });
});
