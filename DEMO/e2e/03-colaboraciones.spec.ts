import { test, expect } from './support/demo';

test('Redes de colaboración', async ({ demo, page }) => {
  await demo.card({ title: 'Redes de colaboración', hu: 'HU09', sub: 'Coautoría entre profesores de la Escuela' });

  await page.goto('/colaboraciones');
  const main = page.getByRole('main');
  await expect(main.getByRole('heading', { name: 'Colaboraciones', level: 1 })).toBeVisible();
  await expect(main.getByRole('tab', { name: 'Coautoría interna' })).toHaveAttribute('aria-selected', 'true');
  const network = main.getByRole('group', { name: 'Red de coautoría entre profesores de la Escuela' });
  await expect(network.getByRole('button').first()).toBeVisible();
  expect(await network.getByRole('button').count()).toBeGreaterThan(20);

  await network.scrollIntoViewIfNeeded();
  await demo.caption('Red de coautoría: cada nodo es un profesor; el tamaño, sus obras');
  await demo.pause(2000);
  await demo.hover(network.getByRole('button', { name: /^Isidro Rafael Amaro Martin/ }), 1500);
  await demo.click(main.getByRole('group', { name: 'Color por' }).getByRole('button', { name: 'Departamento' }));
  await demo.caption('Color por departamento: Computación, Matemáticas y Desarrollo Humano');
  await demo.pause(2500);
});
