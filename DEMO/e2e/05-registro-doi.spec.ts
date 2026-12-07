import { test, expect } from './support/demo';
import { DEMO_DOI, DEMO_RESEARCH_LINE, DEMO_TITLE, PROFESSOR_STATE } from './support/demo-data';

test.use({ storageState: PROFESSOR_STATE });

test('Registro con autocompletado por DOI', async ({ demo, page }) => {
  await demo.card({ title: 'Registro con autocompletado por DOI', hu: 'HU03', sub: 'El profesor registra una obra de relevancia' });

  await page.goto('/dashboard');
  await demo.click(page.getByRole('link', { name: /Registrar obra de relevancia/ }));
  const dialog = page.getByRole('dialog', { name: 'Registrar obra de relevancia' });
  await expect(dialog).toBeVisible();

  await demo.caption(`DOI que no está en la base: ${DEMO_DOI}`, 'side');
  await demo.type(dialog.getByRole('textbox', { name: 'DOI' }), DEMO_DOI, 60);
  await demo.click(dialog.getByRole('button', { name: 'Autocompletar' }));

  // Datos reales de Crossref, consultados por el backend
  await expect(dialog.getByText(/Coincidencia exitosa: Se precargaron \d+ campos desde el DOI/)).toBeVisible();
  await expect(dialog.getByRole('textbox', { name: /^Título/ })).toHaveValue(DEMO_TITLE);
  await expect(dialog.getByRole('textbox', { name: /^Autores/ })).toHaveValue(/Yann LeCun/);
  await expect(dialog.getByRole('textbox', { name: /^Año/ })).toHaveValue('2015');
  const badges = dialog.locator('.prefilled', { hasText: 'Precargado' });
  expect(await badges.count()).toBeGreaterThanOrEqual(3);
  await demo.caption('CA07: los campos llegan de Crossref marcados como «Precargado» y siguen editables', 'side');
  await demo.hover(dialog.getByRole('textbox', { name: /^Título/ }), 1500);
  await demo.hover(dialog.getByRole('textbox', { name: /^Autores/ }), 1200);

  const line = dialog.getByRole('combobox', { name: /^Línea de investigación/ });
  await demo.moveTo(line);
  await line.selectOption({ label: DEMO_RESEARCH_LINE });
  await demo.caption('El profesor completa la línea de investigación y guarda', 'side');
  await demo.pause(900);

  await demo.click(dialog.getByRole('button', { name: 'Guardar producto' }));
  const saved = dialog.getByRole('status').filter({ hasText: 'Producto registrado.' });
  await expect(saved).toBeVisible();
  await expect(saved).toContainText(`«${DEMO_TITLE}»`);
  await expect(saved.locator('strong', { hasText: /^cargado$/ })).toBeVisible();
  await demo.caption('Guardado con estado «cargado»: queda a la espera del Revisor', 'side');
  await demo.hover(saved, 2800);
});
