import { test, expect } from './support/demo';
import { DEMO_TITLE, PROFESSOR } from './support/demo-data';
import { Swagger } from './support/swagger';

test('Notificación al profesor (vía API)', async ({ demo, page }) => {
  await demo.card({ title: 'Notificación al profesor', hu: 'HU08', sub: 'Notificaciones vía API (pantalla en desarrollo)' });

  const swagger = new Swagger(page, demo);
  await swagger.open();
  await demo.caption(`El profesor (${PROFESSOR.username}) inicia sesión y consulta sus notificaciones`, 'top');
  await swagger.login(PROFESSOR.username, PROFESSOR.password);

  const notifications = swagger.operation('get', '/api/v1/notifications');
  await swagger.tryOut(notifications);
  const { code, body } = await swagger.execute(notifications);
  expect(code).toBe('200');
  await expect(body).toContainText(/"unread": [1-9]/);
  await expect(body).toContainText('"title": "Producto aprobado"');
  await expect(body).toContainText(`Tu producto «${DEMO_TITLE}» ha sido aprobado`);
  await demo.caption('CA23: aviso no leído «Producto aprobado» (producto verificado)', 'top');
  await demo.pause(3000);
});
