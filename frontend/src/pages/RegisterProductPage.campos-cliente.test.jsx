/**
 * Cambios pedidos por el cliente en el registro manual (migración 0008):
 * «Obra de relevancia» con subtipo y datos de la edición, línea de investigación «Otra» con
 * texto libre, tipo de investigación, afiliación, cuartil y citas, y formato de proyecto.
 * El formato de proyecto sigue el formulario oficial de inicio de proyectos (migración 0010) y el
 * tipo de investigación usa la lista oficial.
 *
 * El backend se simula con vi.mock; lo que se verifica es lo que el formulario envía.
 */
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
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
    await usuario.selectOptions(campo(/^Tipo de investigación/), 'Básica');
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
        research_type: 'basica',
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

// Las fechas se escriben con fireEvent: el selector de fecha del navegador no se teclea.
const fecha = (nombre, valor) => fireEvent.change(campo(nombre), { target: { value: valor } });

async function proyectoBasico(usuario, autores = 'María García') {
  await datosBasicos(usuario, { autores });
  await usuario.selectOptions(campo(/^Línea de investigación/), 'Computación científica');
  await usuario.type(campo(/^Código institucional/), 'ECMC-INV-2025-02');
}

describe('Formato de proyecto (formulario oficial de inicio de proyectos)', () => {
  it('envía director, grupo, fechas, red, enfoque intercultural, CINE, integrantes y financiamiento', async () => {
    const usuario = renderizar('/products/new?tipo=proyecto');
    await proyectoBasico(usuario, 'María García, Luis Torres');
    await usuario.type(campo(/^Director del proyecto/), 'María García');
    await usuario.selectOptions(campo(/^Grupo de investigación/), 'Data Science and Analytics – DataScienceYT');
    fecha(/^Fecha de inicio/, '2025-03-01');
    fecha(/^Fecha de fin prevista/, '2026-08-31');
    await usuario.selectOptions(campo(/^¿Está asociado a una red/), 'Sí');
    await usuario.type(campo(/^Describe la red/), 'Red CEDIA (nacional)');
    await usuario.selectOptions(campo(/^¿Incorpora un enfoque intercultural/), 'No');
    await usuario.selectOptions(campo(/^Campo detallado/), 'Ciencias computacionales');
    await usuario.selectOptions(campo('Rol de María García'), 'Director');
    await usuario.selectOptions(campo('Rol de Luis Torres'), 'Estudiante de pregrado');
    await usuario.type(campo('Institución de Luis Torres'), 'Yachay Tech');
    await usuario.selectOptions(campo(/^Financiamiento/), 'Externo');
    await usuario.type(campo(/^Entidad financiadora/), 'SENESCYT');

    expect(screen.getByText('Duración del proyecto: 18 meses.')).toBeInTheDocument();
    expect(screen.queryByLabelText(/^Tipo de obra/)).not.toBeInTheDocument();
    await usuario.click(guardar());

    await waitFor(() => expect(createProduct).toHaveBeenCalledTimes(1));
    expect(createProduct).toHaveBeenCalledWith(
      expect.objectContaining({
        type: 'proyecto',
        year: 2025,
        principal_investigator: 'María García',
        research_group: 'Data Science and Analytics – DataScienceYT',
        start_date: '2025-03-01',
        end_date: '2026-08-31',
        in_network: true,
        network_description: 'Red CEDIA (nacional)',
        intercultural_approach: false,
        intercultural_description: null,
        cine_field: 'Ciencias computacionales',
        members: [
          { name: 'María García', role: 'Director', institution: null },
          { name: 'Luis Torres', role: 'Estudiante de pregrado', institution: 'Yachay Tech' },
        ],
        funding_type: 'externo',
        funding_entity: 'SENESCYT',
        work_type: null,
        sjr_quartile: null,
        citations: null,
      }),
    );
  });

  it('sin completar el formato, el proyecto se registra como antes', async () => {
    const usuario = renderizar('/products/new?tipo=proyecto');
    await proyectoBasico(usuario);

    await usuario.click(guardar());

    await waitFor(() => expect(createProduct).toHaveBeenCalledTimes(1));
    expect(createProduct).toHaveBeenCalledWith(
      expect.objectContaining({
        research_group: null,
        start_date: null,
        end_date: null,
        in_network: null,
        cine_field: null,
        members: null,
      }),
    );
  });

  it('la fecha de inicio pone el año de inicio', async () => {
    const usuario = renderizar('/products/new?tipo=proyecto');
    await proyectoBasico(usuario);

    fecha(/^Fecha de inicio/, '2026-02-01');

    expect(campo(/^Año de inicio/)).toHaveValue('2026');
  });

  it.each([
    ['2025-06-01', '2025-01-01', 'La fecha de fin no puede ser anterior a la de inicio.'],
    ['2025-01-01', '2025-04-01', 'El proyecto debe durar entre 6 y 24 meses (ahora: 3).'],
    ['2025-01-01', '2027-06-01', 'El proyecto debe durar entre 6 y 24 meses (ahora: 29).'],
  ])('no guarda un proyecto del %s al %s', async (inicio, fin, mensaje) => {
    const usuario = renderizar('/products/new?tipo=proyecto');
    await proyectoBasico(usuario);
    fecha(/^Fecha de inicio/, inicio);
    fecha(/^Fecha de fin prevista/, fin);

    await usuario.click(guardar());

    expect(await screen.findByText(mensaje)).toBeInTheDocument();
    expect(createProduct).not.toHaveBeenCalled();
  });

  it('exige describir la red y el enfoque intercultural cuando se marca «Sí»', async () => {
    const usuario = renderizar('/products/new?tipo=proyecto');
    await proyectoBasico(usuario);
    await usuario.selectOptions(campo(/^¿Está asociado a una red/), 'Sí');
    await usuario.selectOptions(campo(/^¿Incorpora un enfoque intercultural/), 'Sí');

    await usuario.click(guardar());

    expect(await screen.findByText('Describe la red a la que está asociado el proyecto.')).toBeInTheDocument();
    expect(screen.getByText('Detalla cómo se incorpora el enfoque intercultural.')).toBeInTheDocument();
    expect(createProduct).not.toHaveBeenCalled();
  });

  it('el resumen del proyecto tiene como máximo 200 palabras', async () => {
    const usuario = renderizar('/products/new?tipo=proyecto');
    await proyectoBasico(usuario);
    fireEvent.change(campo(/^Resumen/), { target: { value: Array(201).fill('palabra').join(' ') } });

    expect(screen.getByText('Máximo 200 palabras (201 escritas).')).toBeInTheDocument();
    await usuario.click(guardar());

    expect(await screen.findByText('El resumen del proyecto tiene como máximo 200 palabras.')).toBeInTheDocument();
    expect(createProduct).not.toHaveBeenCalled();
  });

  it('usa la lista oficial de tipo de investigación', () => {
    renderizar('/products/new?tipo=proyecto');

    const opciones = [...campo(/^Tipo de investigación/).options].map((opcion) => opcion.textContent);
    expect(opciones).toEqual([
      'Sin especificar',
      'Aplicada',
      'Básica',
      'Desarrollo experimental',
      'Innovación tecnológica',
      'Formativa',
    ]);
  });
});
