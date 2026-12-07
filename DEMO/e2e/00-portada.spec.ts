import { test, expect } from './support/demo';
import { TEAM } from './support/demo-data';

const DEMO_DATE = process.env.DEMO_DATE ?? 'Diciembre de 2026';

test('Portada', async ({ demo, page }) => {
  await demo.card(
    {
      eyebrow: 'Demo del sistema',
      title: 'SIMAPCI — Sistema de Producción Científica',
      hu: 'ECMC · Yachay Tech',
      sub: `${TEAM.join(' · ')}\n${DEMO_DATE}`,
    },
    4,
  );
  await expect(page.getByRole('heading', { name: /SIMAPCI/ })).toBeVisible();
});
