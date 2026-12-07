import { test, expect } from './support/demo';
import { DEMO_DOI, DEMO_RESEARCH_LINE, PROFESSOR_STATE } from './support/demo-data';

test.use({ storageState: PROFESSOR_STATE });

test('Validación de duplicado', async ({ demo, page }) => {
  await demo.card({ title: 'Validación de duplicados', hu: 'HU07', sub: 'El mismo DOI no se registra dos veces' });

  await page.goto('/products/new?tipo=publicacion');
  const dialog = page.getByRole('dialog', { name: 'Registrar obra de relevancia' });
  await expect(dialog).toBeVisible();

  await demo.caption(`Se intenta registrar otra vez ${DEMO_DOI}`, 'side');
  await demo.type(dialog.getByRole('textbox', { name: 'DOI' }), DEMO_DOI, 35);
  await demo.click(dialog.getByRole('button', { name: 'Autocompletar' }));
  await expect(dialog.getByText(/Coincidencia exitosa/)).toBeVisible();
  await dialog.getByRole('combobox', { name: /^Línea de investigación/ }).selectOption({ label: DEMO_RESEARCH_LINE });

  await demo.click(dialog.getByRole('button', { name: 'Guardar producto' }));
  const alert = dialog.getByRole('alert').filter({ hasText: 'Ya existe un producto registrado con este DOI' });
  await expect(alert).toBeVisible();
  await expect(alert).toContainText('no se guardó para no duplicarlo');
  await demo.caption('CA19 y CA20: se verifica antes de guardar y no se duplica', 'side');
  await demo.hover(alert, 3000);
});
