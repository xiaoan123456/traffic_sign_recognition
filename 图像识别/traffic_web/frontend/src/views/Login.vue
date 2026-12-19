<template>
  <div class="login-page">
    <div class="login-glow a"></div>
    <div class="login-glow b"></div>

    <div class="login-card">
      <div class="login-brand">
        <div class="login-badge">🚦</div>
        <h1>交通路牌智能识别系统</h1>
        <p>Traffic Sign Intelligent Recognition</p>
      </div>

      <div class="login-tabs" :class="{ register: mode === 'register' }">
        <button class="login-tab" :class="{ active: mode === 'login' }" @click="switchMode('login')">登录</button>
        <button class="login-tab" :class="{ active: mode === 'register' }" @click="switchMode('register')">注册</button>
      </div>

      <form @submit.prevent="submit">
        <div class="login-field">
          <span class="fi">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
              <circle cx="12" cy="8" r="3.4"/><path d="M5 20c0-3.4 3.1-5.5 7-5.5s7 2.1 7 5.5"/>
            </svg>
          </span>
          <input v-model.trim="form.username" class="form-control" placeholder="请输入账号" autocomplete="username" required />
        </div>

        <div class="login-field">
          <span class="fi">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
              <rect x="4.5" y="10" width="15" height="10" rx="2.2"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10"/>
            </svg>
          </span>
          <input v-model="form.password" type="password" class="form-control" placeholder="请输入密码" autocomplete="current-password" required />
        </div>

        <div v-if="mode === 'register'" class="login-field">
          <span class="fi">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
              <rect x="4.5" y="10" width="15" height="10" rx="2.2"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10"/><path d="m9.5 15 2 2 3.5-3.5"/>
            </svg>
          </span>
          <input v-model="form.confirm" type="password" class="form-control" placeholder="请再次输入密码" autocomplete="new-password" required />
        </div>

        <div v-if="error" class="login-error">{{ error }}</div>

        <button class="btn-tech primary login-submit" :disabled="loading">
          <span v-if="loading" class="spin"></span>
          <span>{{ loading ? '处理中…' : (mode === 'login' ? '登 录' : '注 册') }}</span>
        </button>
      </form>

      <div class="login-note">管理员默认账号：admin / 123456</div>
    </div>

    <div class="login-foot">TRAFFIC VISION · ADAS PLATFORM V2.4 · 安全会话已加密</div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import api, { errorMessage } from '../api/request'
import { toast } from '../composables/useToast'

const router = useRouter()
const mode = ref('login')
const loading = ref(false)
const error = ref('')

const form = reactive({ username: '', password: '', confirm: '' })

onMounted(() => {
  const token = localStorage.getItem('token')
  const role = localStorage.getItem('role')
  if (token) {
    router.replace(role === 'admin' ? '/admin/index' : '/user/index')
  }
})

function switchMode(next) {
  mode.value = next
  error.value = ''
  form.password = ''
  form.confirm = ''
}

async function submit() {
  error.value = ''
  loading.value = true
  try {
    if (mode.value === 'register') {
      if (form.password !== form.confirm) {
        error.value = '两次输入的密码不一致'
        return
      }
      await api.post('/register', { username: form.username, password: form.password })
      toast('注册成功，请使用新账号登录', 'success')
      switchMode('login')
      return
    }

    const data = await api.post('/login', {
      username: form.username,
      password: form.password
    })
    localStorage.setItem('token', data.access_token)
    localStorage.setItem('role', data.role)
    localStorage.setItem('uid', String(data.uid))
    localStorage.setItem('username', data.username)
    toast('登录成功，欢迎回来', 'success')
    router.push(data.role === 'admin' ? '/admin/index' : '/user/index')
  } catch (err) {
    error.value = errorMessage(err, '操作失败，请重试')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-error {
  margin: 4px 0 12px;
  padding: 8px 11px;
  border-radius: 8px;
  border: 1px solid rgba(255, 77, 79, 0.32);
  background: rgba(255, 77, 79, 0.08);
  color: #ff9a9b;
  font-size: 11.5px;
}
</style>
