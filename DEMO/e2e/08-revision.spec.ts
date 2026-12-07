import { test, expect } from './support/demo';
import { DEMO_DOI, DEMO_TITLE, REVIEWER } from './support/demo-data';
import { Swagger } from './support/swagger';
import { API_URL } from '../playwright.config';

test('Revisión del Revisor (vía API)', async ({ demo, page }) => {
  await demo.card({
    title: 'Revisión del Revisor',
    hu: 'HU12',
    sub: 'Revisión vía API (pantalla en desarrollo)',
  });

  const swagger = new Swagger(page, demo);
  await swagger.open();
  await demo.caption('El Revisor aún no tiene pantalla: se usa la API real desde Swagger UI', 'top');
  await swagger.login(REVIEWER.username, REVIEWER.password);

  // Cola de revisión
  const queue = swagger.operation('get', '/api/v1/products/review-queue');
  await swagger.tryOut(queue);
  const listed = await swagger.execute(queue);
  expect(listed.code).toBe('200');
  await expect(listed.body).toContainText(`"title": "${DEMO_TITLE}"`);
  await expect(listed.body).toContainText(`"doi": "${DEMO_DOI}"`);
  await demo.caption(`Cola de revisión: «${DEMO_TITLE}» está en estado «cargado»`, 'top');
  await demo.pause(2200);
  await queue.locator('.opblock-summary').click();

  // Id del producto: la misma cola, leída con la sesión del Revisor
  const response = await page.request.get(`${API_URL}/api/v1/products/review-queue`);
  expect(response.status()).toBe(200);
  const product = (await response.json()).find((item: { doi: string | null }) => item.doi === DEMO_DOI);
  expect(product?.status).toBe('cargado');

  const review = swagger.operation('patch', '/api/v1/products/{product_id}/review');
  await swagger.tryOut(review);
  await swagger.param(review, 'product_id', product.id);
  await swagger.body(review, JSON.stringify({ decision: 'verificado' }, null, 2));
  await demo.caption('CA36: el Revisor aprueba el producto (decision = «verificado»)', 'top');
  const decided = await swagger.execute(review);
  expect(decided.code).toBe('200');
  await expect(decided.body).toContainText('"status": "verificado"');
  await expect(decided.body).toContainText('"reviewed_by"');
  await demo.caption('Queda «verificado», con el Revisor y la fecha; el profesor recibe una notificación', 'top');
  await demo.pause(3000);
});
