/**
 * Cambios pedidos por el cliente en el registro manual (migración 0008):
 * «Obra de relevancia» con subtipo y datos de la edición, línea de investigación «Otra» con
 * texto libre, tipo de investigación, afiliación, cuartil y citas, y formato de proyecto.
 *
 * El backend se simula con vi.mock; lo que se verifica es lo que el formulario envía.
 */
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import RegisterProductPage from './RegisterProductPage';
import { checkProductExistence, createProduct } from '../services/productService';

vi.mock('../services/productService', async (importOriginal) => ({
  ...(await importOriginal()),
  lookupDoi: vi.fn(),
  createProduct: vi.fn(),
  checkProductExistence: vi.fn(),
}));

function renderizar(ruta = '/products/new') {
  const usuario = userEvent.setup();
  render(
    <MemoryRouter initialEntries={[ruta]}>
      <RegisterProductPage />
    </MemoryRouter>,
  );
  return usuario;
}

const campo = (nombre) => screen.getByLabelText(nombre);
const guardar = () => screen.getByRole('button', { name: 'Guardar producto' });

async function datosBasicos(usuario, { autores = 'María García' } = {}) {
  await usuario.type(campo(/^Título/), 'Redes neuronales para cultivos andinos');
  await usuario.type(campo(/^(Autores|Investigadores participantes)/), autores);
  await usuario.type(campo(/^Año/), '2025');
}

beforeEach(() => {
  vi.mocked(createProduct).mockReset();
  vi.mocked(createProduct).mockResolvedValue({ id: 'p-1' });
  vi.mocked(checkProductExistence).mockReset();
  vi.mocked(checkProductExistence).mockResolvedValue({ verifiable: true, exists: false });
});

describe('Obra de relevancia', () => {
  it('reemplaza a «Publicación» en el tipo de producto y en el título de la ventana', () => {
    renderizar();

    expect(screen.getByRole('radio', { name: /Obra de relevancia/ })).toBeChecked();
    expect(screen.getByRole('heading', { name: 'Registrar obra de relevancia' })).toBeInTheDocument();
    expect(campo(/^Tipo de obra/)).toHaveValue('articulo');
  });

  it('envía subtipo, tipo de investigación, afiliación, edición, cuartil y citas', async () => {
    const usuario = renderizar();
    await datosBasicos(usuario);
    await usuario.selectOptions(campo(/^Línea de investigación/), 'Inteligencia artificial');
    await usuario.selectOptions(campo(/^Tipo de obra/), 'Capítulo de libro');
    await usuario.selectOptions(campo(/^Tipo de investigación/), 'Revisión sistemática');
    await usuario.selectOptions(campo(/^Tipo de afiliación/), 'Yachay Tech y otra institución');
    await usuario.type(campo(/^Casa editorial/), 'Springer');
    await usuario.type(campo(/^ISSN o ISBN/), '2194-5357');
    await usuario.type(campo(/^Volumen/), '12');
    await usuario.type(campo(/^Número/), '3');
    await usuario.type(campo(/^Páginas/), '101-118');
    await usuario.selectOptions(campo(/^Cuartil SJR/), 'Q2');
    await usuario.type(campo(/^Citas/), '4');

    await usuario.click(guardar());

    await waitFor(() => expect(createProduct).toHaveBeenCalledTimes(1));
    expect(createProduct).toHaveBeenCalledWith(
      expect.objectContaining({
        type: 'publicacion',
        work_type: 'capitulo_libro',
        research_type: 'revision_sistematica',
        affiliation_type: 'yachay_y_otra',
        publisher: 'Springer',
        issn: '2194-5357',
        volume: '12',
        issue: '3',
        pages: '101-118',
        sjr_quartile: 'Q2',
        citations: 4,
        research_line_other: null,
        principal_investigator: null,
        funding_type: null,
      }),
    );
  });

  it('no guarda si las citas no son un número entero', async () => {
    const usuario = renderizar();
    await datosBasicos(usuario);
    await usuario.selectOptions(campo(/^Línea de investigación/), 'Ciencia de datos');
    await usuario.type(campo(/^Citas/), 'muchas');

    await usuario.click(guardar());

    expect(await screen.findByText('Las citas deben ser un número entero desde 0.')).toBeInTheDocument();
    expect(createProduct).not.toHaveBeenCalled();
  });
});

describe('Línea de investigación «Otra»', () => {
  it('muestra un campo para escribirla y lo exige antes de guardar', async () => {
    const usuario = renderizar();
    await datosBasicos(usuario);
    expect(screen.queryByLabelText(/^Escribe la otra línea/)).not.toBeInTheDocument();

    await usuario.selectOptions(campo(/^Línea de investigación/), 'Otra (escribir)');
    await usuario.click(guardar());

    expect(await screen.findByText('Escribe la línea de investigación.')).toBeInTheDocument();
    expect(createProduct).not.toHaveBeenCalled();
    expect(campo(/^Escribe la otra línea/)).toHaveFocus();
  });

  it('envía la línea escrita', async () => {
    const usuario = renderizar();
    await datosBasicos(usuario);
    await usuario.selectOptions(campo(/^Línea de investigación/), 'Otra (escribir)');
    await usuario.type(campo(/^Escribe la otra línea/), '  Bioinformática ');

    await usuario.click(guardar());

    await waitFor(() => expect(createProduct).toHaveBeenCalledTimes(1));
    expect(createProduct).toHaveBeenCalledWith(
      expect.objectContaining({ research_line: 'Otra', research_line_other: 'Bioinformática' }),
    );
  });
});

describe('Formato de proyecto', () => {
  it('envía investigador principal, fin previsto y financiamiento, sin campos de obra', async () => {
    const usuario = renderizar('/products/new?tipo=proyecto');
    await datosBasicos(usuario, { autores: 'María García, Luis Torres' });
    await usuario.selectOptions(campo(/^Línea de investigación/), 'Computación científica');
    await usuario.type(campo(/^Código institucional/), 'ECMC-INV-2025-02');
    await usuario.type(campo(/^Investigador principal/), 'María García');
    await usuario.type(campo(/^Fin previsto/), '2027');
    await usuario.selectOptions(campo(/^Financiamiento/), 'Externo');
    await usuario.type(campo(/^Entidad financiadora/), 'SENESCYT');

    expect(screen.queryByLabelText(/^Tipo de obra/)).not.toBeInTheDocument();
    await usuario.click(guardar());

    await waitFor(() => expect(createProduct).toHaveBeenCalledTimes(1));
    expect(createProduct).toHaveBeenCalledWith(
      expect.objectContaining({
        type: 'proyecto',
        principal_investigator: 'María García',
        end_year: 2027,
        funding_type: 'externo',
        funding_entity: 'SENESCYT',
        work_type: null,
        sjr_quartile: null,
        citations: null,
      }),
    );
  });

  it('no guarda un proyecto que termina antes de empezar', async () => {
    const usuario = renderizar('/products/new?tipo=proyecto');
    await datosBasicos(usuario);
    await usuario.selectOptions(campo(/^Línea de investigación/), 'Computación científica');
    await usuario.type(campo(/^Código institucional/), 'ECMC-INV-2025-03');
    await usuario.type(campo(/^Fin previsto/), '2020');

    await usuario.click(guardar());

    expect(await screen.findByText('El proyecto no puede terminar antes de empezar.')).toBeInTheDocument();
    expect(createProduct).not.toHaveBeenCalled();
  });
});
