/**
 * D-15 (T-HU04-05, PGPCECMC-44): la carga del PDF envía el tipo de producto elegido, para que el
 * backend solo cuente y pida los campos de ese tipo (un proyecto no pide «editorial o evento»).
 * La prueba de pantalla simula este servicio, así que aquí se comprueba lo que de verdad se envía.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from './api';
import { uploadAndExtractPdf } from './productService';

vi.mock('./api', () => ({ api: { post: vi.fn() } }));

const pdf = () => new File(['%PDF-1.4'], 'proyecto.pdf', { type: 'application/pdf' });

describe('uploadAndExtractPdf', () => {
  beforeEach(() => {
    api.post.mockReset();
    api.post.mockResolvedValue({ data: { extraction: {} } });
  });

  it('envía el archivo y el tipo de producto a /integrations/upload', async () => {
    const archivo = pdf();
    await uploadAndExtractPdf(archivo, 'proyecto');

    const [url, datos] = api.post.mock.calls[0];
    expect(url).toBe('/integrations/upload');
    expect(datos.get('file')).toBe(archivo);
    expect(datos.get('product_type')).toBe('proyecto');
  });

  it('sin tipo elegido no envía product_type', async () => {
    await uploadAndExtractPdf(pdf());
    expect(api.post.mock.calls[0][1].has('product_type')).toBe(false);
  });
});
