import { defineConfig, mergeConfig } from 'vitest/config'
import viteConfig from './vite.config.ts'

export default mergeConfig(
  viteConfig,
  defineConfig({
    // own cache folder: a running `vite` dev server keeps a lock in node_modules/.vite that breaks vitest's start
    cacheDir: 'node_modules/.vite-vitest',
    test: {
      environment: 'jsdom',
      globals: true,
      setupFiles: './src/test/setup.ts',
    },
  }),
)
