import { test, expect } from './support/demo';
import { REPO_URL, TEAM } from './support/demo-data';

test('Cierre', async ({ demo, page }) => {
  await demo.card({ eyebrow: 'SIMAPCI · ECMC Yachay Tech', title: 'Gracias', hu: REPO_URL, sub: TEAM.join(' · ') }, 4);
  await expect(page.getByRole('heading', { name: 'Gracias' })).toBeVisible();
});
