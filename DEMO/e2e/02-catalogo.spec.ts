import { test, expect } from './support/demo';

test('Catálogo público y filtros', async ({ demo, page }) => {
  await demo.card({ title: 'Catálogo público y filtros', hu: 'HU05 · HU06', sub: 'Producción verificada de la Escuela' });

  await page.goto('/produccion');
  const main = page.getByRole('main');
  await expect(main.getByRole('heading', { name: 'Producción científica', level: 1 })).toBeVisible();
  const count = main.locator('.catalog-count');
  await expect(count).toHaveText('1015 productos');
  await demo.caption('HU05: catálogo público, sin iniciar sesión');
  await demo.pause(1200);

  // Cada filtro con una pausa: así se ve el cambio y no se pisan las actualizaciones de la URL
  const select = async (label: string, option: { label?: string; value?: string }) => {
    const field = main.getByLabel(label, { exact: true });
    await demo.moveTo(field);
    await field.selectOption(option);
    await demo.pause(900);
  };
  await demo.caption('CA16: los filtros se combinan (tipo, profesor y periodo)');
  await select('Tipo de producto', { label: 'Obra de relevancia' });
  await select('Profesor', { label: 'Hugo Leiva' });
  await select('Desde el año', { value: '2020' });

  const chips = main.getByRole('list', { name: 'Filtros aplicados' });
  await expect(chips.getByRole('button', { name: /Tipo: Obra de relevancia/ })).toBeVisible();
  await expect(chips.getByRole('button', { name: /Profesor: Hugo Leiva/ })).toBeVisible();
  await expect(chips.getByRole('button', { name: /Periodo: Desde 2020/ })).toBeVisible();
  await expect(count).not.toHaveText('1015 productos');
  await expect(count).toHaveText(/^\d+ productos?$/);
  await demo.caption('Los filtros activos quedan a la vista y se pueden quitar uno a uno');
  await demo.hover(chips, 1600);

  // Caso sin resultados: un profesor de Matemáticas no tiene obras en Inteligencia artificial
  await select('Línea de investigación', { label: 'Inteligencia artificial' });
  await expect(main.getByRole('heading', { name: 'Ningún producto coincide con estos filtros' })).toBeVisible();
  await demo.caption('Sin resultados: el catálogo lo dice y ofrece limpiar los filtros');
  await demo.pause(2200);

  await demo.click(chips.getByRole('button', { name: /Quitar filtro Línea/ }));
  const firstProduct = main.getByRole('heading', { level: 3 }).first().getByRole('link');
  await expect(firstProduct).toBeVisible();
  const title = (await firstProduct.innerText()).trim();
  await demo.caption('Detalle de una obra del catálogo');
  await demo.click(firstProduct);
  await expect(page).toHaveURL(/\/produccion\/[0-9a-f-]{36}/);
  await expect(main.getByRole('heading', { level: 1 })).toHaveText(title);
  await demo.pause(1200);
  await demo.scroll(350);
  await demo.pause(1500);
});
