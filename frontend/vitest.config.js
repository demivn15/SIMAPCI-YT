// Configuración de pruebas del frontend (Camilo Vásquez, tester - T-HU03-08).
// Se mantiene aparte de vite.config.js para no tocar la configuración de la app.
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'happy-dom',
    setupFiles: ['./vitest.setup.js'],
    include: ['src/**/*.test.{js,jsx}'],
    // Los formularios grandes (registro de obra) tardan más con muchos workers en paralelo.
    testTimeout: 20000,
    hookTimeout: 20000,
    // Limita los workers para no saturar el CPU en equipos con muchos núcleos.
    maxWorkers: '50%',
  },
});
