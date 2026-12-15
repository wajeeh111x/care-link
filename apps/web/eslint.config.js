import astro from 'eslint-plugin-astro';
import ts from 'typescript-eslint';
export default [
  { ignores: ['dist/**', '.astro/**', '.vercel/**'] },
  ...ts.configs.recommended,
  ...astro.configs.recommended,
];
