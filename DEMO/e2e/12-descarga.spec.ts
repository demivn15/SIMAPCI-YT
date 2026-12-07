import { test, expect } from './support/demo';

test('Descarga filtrada (estado real)', async ({ demo, page }) => {
  await demo.card({ title: 'Descarga filtrada', hu: 'HU11', sub: 'Control de descarga con los filtros del catálogo' });

  await page.goto('/produccion?type=publicacion&year_from=2020');
  const main = page.getByRole('main');
  await expect(main.getByRole('list', { name: 'Filtros aplicados' })).toBeVisible();
  await demo.caption('Formato de descarga y botón «Descargar», con los filtros aplicados');

  const format = main.getByRole('combobox', { name: 'Formato de descarga' });
  await demo.moveTo(format);
  await format.selectOption({ label: 'Excel (.xlsx)' });
  await demo.pause(700);
  await demo.click(main.getByRole('button', { name: 'Descargar' }));

  // Estado real en main: GET /products/catalog/export aún no existe en el backend (404)
  const notice = main.getByText('La descarga todavía no está disponible. Inténtelo más adelante.');
  await expect(notice).toBeVisible();
  await demo.caption('Estado real: el backend aún no publica la exportación; la pantalla lo avisa');
  await demo.hover(notice, 2800);
});
