import { test, expect } from './support/demo';
import { DEAN } from './support/demo-data';

test('Vista del Decano: comparar profesores', async ({ demo, page }) => {
  await demo.card({ title: 'Vista del Decano', hu: 'Rol Decano', sub: 'Comparación de profesores' });

  await page.goto('/login');
  const dialog = page.getByRole('dialog');
  await demo.caption('El decano entra con LDAP (grupo ship_crew)');
  await demo.type(dialog.getByLabel('Usuario institucional'), DEAN.username, 70);
  await demo.type(dialog.getByLabel('Contraseña', { exact: true }), DEAN.password, 70);
  await demo.click(dialog.getByRole('button', { name: 'Iniciar sesión' }));
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole('complementary').getByText('Decano', { exact: true })).toBeVisible();

  const nav = page.getByRole('navigation', { name: 'Navegación principal' });
  await demo.click(nav.getByRole('link', { name: 'Comparar docentes' }));
  const main = page.getByRole('main');
  await expect(main.getByRole('heading', { name: 'Comparar docentes', level: 1 })).toBeVisible();

  const search = main.getByRole('searchbox', { name: 'Buscar profesor para agregar' });
  const results = main.getByRole('list', { name: 'Resultados de la búsqueda' });
  await demo.caption('Solo el Decano ve «Comparar docentes»');
  for (const [query, name] of [['Leiva', 'Hugo Leiva'], ['Amaro', 'Isidro Rafael Amaro Martin']]) {
    await demo.type(search, query, 60);
    await demo.click(results.getByRole('button', { name: new RegExp(`^${name}`) }));
  }
  await expect(main.getByRole('heading', { name: 'Profesores a comparar (2 de 4)' })).toBeVisible();
  const table = main.getByRole('heading', { name: 'Indicadores lado a lado' });
  await expect(table).toBeVisible();
  await table.scrollIntoViewIfNeeded();
  await demo.caption('Indicadores de dos profesores lado a lado');
  await demo.pause(2500);
});
