import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { test, expect } from './support/demo';
import { PROFESSOR, PROFESSOR_STATE } from './support/demo-data';

test('Login LDAP del profesor (primer acceso)', async ({ demo, page }) => {
  await demo.card({ title: 'Inicio de sesión del profesor', hu: 'HU01 · HU02', sub: 'Credenciales institucionales (LDAP)' });

  await page.goto('/inicio');
  await demo.click(page.getByRole('link', { name: 'Iniciar sesión' }));
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await demo.caption('Usuario del LDAP de prueba, grupo de profesores (admin_staff)');
  await demo.type(dialog.getByLabel('Usuario institucional'), PROFESSOR.username, 90);
  await demo.type(dialog.getByLabel('Contraseña', { exact: true }), PROFESSOR.password, 90);

  // Se observa (sin modificarla) la respuesta real del backend al login
  const loginResponse = page.waitForResponse((r) => r.url().endsWith('/auth/login') && r.request().method() === 'POST');
  await demo.click(dialog.getByRole('button', { name: /Iniciar sesión|Ingresar|Entrar/ }));
  const response = await loginResponse;
  expect(response.status()).toBe(200);
  const body = await response.json();
  // La escena parte sin la cuenta (prepare_demo_db la borra): es un primer acceso real
  expect(body.account_created).toBe(true);

  await expect(page).toHaveURL(/\/dashboard$/);
  const main = page.getByRole('main');
  await expect(main.getByText(`Hola, ${PROFESSOR.name}`)).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Mi panel' })).toBeVisible();
  await expect(page.getByRole('complementary').getByText('Profesor', { exact: true })).toBeVisible();
  await demo.caption('Primer acceso: el perfil se creó con los datos de LDAP y llega a «Mi panel»');
  await demo.hover(page.getByRole('complementary').getByText(PROFESSOR.name), 1500);
  await demo.hover(main.getByRole('heading', { name: 'Accesos rápidos' }), 2000);

  // La sesión del profesor se reutiliza en las escenas 5, 6, 7 y 9
  mkdirSync(path.dirname(PROFESSOR_STATE), { recursive: true });
  await page.context().storageState({ path: PROFESSOR_STATE });
});
