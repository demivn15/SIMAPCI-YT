import { test, expect } from './support/demo';

test('Dashboard de la Escuela (visitante)', async ({ demo, page }) => {
  await demo.card({ title: 'Dashboard de la Escuela', hu: 'HU09 · HU10', sub: 'Vista pública, sin iniciar sesión' });

  await page.goto('/inicio');
  const main = page.getByRole('main');
  await expect(main.getByRole('heading', { name: 'La Escuela en cifras', level: 1 })).toBeVisible();
  // Indicadores calculados desde la base: 1015 obras verificadas de la carga de demo
  const kpi = (term: string) => main.locator('dt', { hasText: term }).locator('xpath=following-sibling::dd[1]');
  await expect(kpi('Publicaciones verificadas')).toHaveText('1.015');
  await expect(kpi('Profesores con producción')).toHaveText(/\d+/);
  await expect(kpi('Índice h de la Escuela')).toHaveText(/\d+/);

  await demo.caption('Indicadores de la Escuela calculados desde la base (1.015 obras verificadas)');
  await demo.hover(main.locator('dt', { hasText: 'Citas' }), 900);
  await demo.hover(main.locator('dt', { hasText: 'Índice h de la Escuela' }), 900);

  const perYear = main.getByRole('region', { name: 'Publicaciones por año' });
  await perYear.scrollIntoViewIfNeeded();
  await expect(perYear.locator('.recharts-surface').first()).toBeVisible();
  await demo.caption('Evolución anual de las publicaciones, por cuartil SJR');
  await demo.click(perYear.getByRole('button', { name: 'Toda la serie' }));
  await demo.pause(1500);

  const citations = main.getByRole('region', { name: 'Citas por año de publicación' });
  await citations.scrollIntoViewIfNeeded();
  await expect(citations.locator('.recharts-surface').first()).toBeVisible();
  await demo.caption('Citas por año de publicación (OpenAlex)');
  await demo.pause(1800);

  await demo.click(page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Docentes' }));
  await expect(main.getByRole('heading', { name: 'Docentes', level: 1 })).toBeVisible();
  const table = main.getByRole('region', { name: 'Producción por profesor' }).getByRole('table');
  await expect(table.getByRole('row').nth(1)).toBeVisible();
  expect(await table.getByRole('row').count()).toBeGreaterThan(10);
  await demo.caption('Obras, citas e índice h de cada profesor');
  await demo.pause(1200);
  await demo.click(table.getByRole('button', { name: 'Índice h' }));
  await demo.pause(1800);
});
