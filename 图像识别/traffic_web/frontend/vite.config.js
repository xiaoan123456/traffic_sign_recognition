import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const backend = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      // 只代理 /api，避免拦截前端 /login 页面路由；后端同时提供 /api/login 与 /api/register
      '/api': {
        target: backend,
        changeOrigin: true
      }
    }
  }
})
