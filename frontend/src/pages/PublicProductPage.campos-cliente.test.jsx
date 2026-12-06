/**
 * Detalle público y catálogo con los campos pedidos por el cliente (migración 0008): subtipo de
 * obra de relevancia, edición, tipo de investigación, afiliación, formato de proyecto y el
 * filtro «Otras líneas».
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
  research_type: 'empirica',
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
    expect(valor('Tipo de investigación')).toHaveTextContent('Empírica');
    expect(valor('Tipo de afiliación')).toHaveTextContent('Yachay Tech y otra institución');
    expect(valor('Línea de investigación')).toHaveTextContent('Bioinformática');
  });

  it('muestra el formato del proyecto', async () => {
    detalle(PROYECTO);

    expect(await screen.findByText('Proyecto de investigación')).toBeInTheDocument();
    expect(valor('Investigador principal')).toHaveTextContent('Luis Torres');
    expect(valor('Fin previsto')).toHaveTextContent('2026');
    expect(valor('Financiamiento')).toHaveTextContent('Externo · SENESCYT');
    expect(screen.queryByText('Tipo de obra')).not.toBeInTheDocument();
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
