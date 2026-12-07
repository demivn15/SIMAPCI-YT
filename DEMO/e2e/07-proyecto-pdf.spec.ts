import path from 'node:path';
import { test, expect } from './support/demo';
import { PROFESSOR_STATE } from './support/demo-data';

test.use({ storageState: PROFESSOR_STATE });

// Generado por DEMO/scripts/generar_pdf_proyecto.py con los helpers de tests/support/portadas_proyecto.py
const PROJECT_PDF = path.resolve('assets', 'proyecto-demo.pdf');

test('Proyecto desde PDF', async ({ demo, page }) => {
  await demo.card({ title: 'Proyecto desde un PDF', hu: 'HU04', sub: 'Extracción automática de los campos de la portada' });

  await page.goto('/dashboard');
  await demo.click(page.getByRole('link', { name: /Registrar proyecto/ }));
  const dialog = page.getByRole('dialog', { name: 'Registrar proyecto' });
  await expect(dialog).toBeVisible();

  await demo.caption('Se sube la portada de un proyecto en PDF', 'side');
  const chooser = page.waitForEvent('filechooser');
  await demo.click(dialog.getByText('Seleccionar archivo', { exact: true }));
  await (await chooser).setFiles(PROJECT_PDF);

  const notice = dialog.getByText(/Se precargaron 6 campos desde el documento/);
  await expect(notice).toBeVisible();
  await expect(dialog.getByRole('textbox', { name: /^Título/ })).toHaveValue('Modelos de optimización para redes eléctricas inteligentes');
  await expect(dialog.getByRole('textbox', { name: /^Investigadores participantes/ })).toHaveValue(/María García/);
  await expect(dialog.getByRole('textbox', { name: /^Año/ })).toHaveValue('2025');
  await expect(dialog.getByRole('textbox', { name: /^Código/ })).toHaveValue('ECMC-2025-04');
  await demo.caption('CA10 y CA12: campos extraídos de la portada, marcados y editables', 'side');
  await demo.hover(notice, 2200);
  await demo.hover(dialog.getByRole('textbox', { name: /^Título/ }), 1200);
  await demo.hover(dialog.getByRole('textbox', { name: /^Investigadores participantes/ }), 1200);
  await dialog.getByRole('textbox', { name: /^Código/ }).scrollIntoViewIfNeeded();
  await demo.hover(dialog.getByRole('textbox', { name: /^Código/ }), 1800);
});
