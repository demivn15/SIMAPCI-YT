import { test, expect } from './support/demo';
import { DEMO_DOI, DEMO_TITLE } from './support/demo-data';

test('El producto aprobado aparece en el catálogo', async ({ demo, page }) => {
  await demo.card({ title: 'El producto llega al catálogo', hu: 'HU12', sub: 'Solo lo verificado es público' });

  await page.goto('/produccion');
  const main = page.getByRole('main');
  await expect(main.locator('.catalog-count')).toHaveText('1016 productos');
  await demo.caption('CA36: tras la aprobación, el catálogo pasa de 1015 a 1016 productos');
  await demo.type(main.getByRole('searchbox'), DEMO_DOI, 60);
  await demo.click(main.getByRole('button', { name: 'Buscar' }));
  const result = main.getByRole('heading', { level: 3, name: DEMO_TITLE, exact: true });
  await expect(result).toBeVisible();
  await demo.hover(result, 2200);
});
