import { defineConfig } from 'astro/config';
import node from '@astrojs/node';
import vercel from '@astrojs/vercel';
import tailwindcss from '@tailwindcss/vite';

// Keep the local standalone Node server while using the official Vercel SSR
// adapter in Vercel builds.
const adapter = process.env.VERCEL ? vercel() : node({ mode: 'standalone' });

export default defineConfig({ output: 'server', adapter, vite: { plugins: [tailwindcss()] } });
