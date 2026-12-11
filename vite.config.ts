import { defineConfig } from 'vite';

// Relative base: the build works from any folder.
export default defineConfig({
  base: './',
  build: { target: 'es2022' },
});
