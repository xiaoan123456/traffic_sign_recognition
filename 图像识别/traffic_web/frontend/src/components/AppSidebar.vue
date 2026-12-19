<template>
  <aside class="sidebar glass">
    <div class="sidebar-brand">
      <div class="brand-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="#5aa2ff" stroke-width="1.5" stroke-linejoin="round">
          <rect x="7" y="2.5" width="10" height="19" rx="4"/>
          <circle cx="12" cy="7.4" r="1.6" fill="#ff4d4f" stroke="none"/>
          <circle cx="12" cy="12" r="1.6" fill="#ffb020" stroke="none"/>
          <circle cx="12" cy="16.6" r="1.6" fill="#00b42a" stroke="none"/>
        </svg>
      </div>
      <div class="brand-text">
        <h2>交通路牌识别</h2>
        <p>AI Vision Platform</p>
      </div>
    </div>

    <nav class="sidebar-nav">
      <div class="nav-caption">{{ caption }}</div>
      <div
        v-for="item in items"
        :key="item.key"
        class="nav-item"
        :class="{ active: active === item.key }"
        role="button"
        tabindex="0"
        @click="$emit('select', item.key)"
        @keydown.enter="$emit('select', item.key)"
      >
        <svg v-if="item.icon === 'home'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <path d="M3 10.5 12 3l9 7.5"/><path d="M5.5 9.5V21h13V9.5"/><path d="M10 21v-6h4v6"/>
        </svg>
        <svg v-else-if="item.icon === 'history'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 1.8"/>
        </svg>
        <svg v-else-if="item.icon === 'dashboard'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round">
          <rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/>
          <rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>
        </svg>
        <svg v-else-if="item.icon === 'users'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="9" cy="8" r="3.2"/><path d="M3.5 20c0-3 2.5-5 5.5-5s5.5 2 5.5 5"/>
          <path d="M16 5.4a3 3 0 0 1 0 5.4M17.5 15.4c2 .5 3.5 2.2 3.5 4.6"/>
        </svg>
        <svg v-else-if="item.icon === 'records'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <path d="M5 4.5h14v15H5z"/><path d="M8.5 9h7M8.5 12.5h7M8.5 16h4.5"/>
        </svg>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5V5.5Z"/>
          <path d="M4 20.5A2.5 2.5 0 0 1 6.5 18H20v3H6.5A2.5 2.5 0 0 1 4 20.5Z"/>
        </svg>
        <span>{{ item.label }}</span>
        <i class="nav-dot"></i>
      </div>
    </nav>

    <div class="sidebar-user">
      <div class="su-row">
        <div class="su-avatar">{{ initial }}</div>
        <div class="su-meta">
          <b>{{ user }}</b>
          <span>{{ roleLabel }}</span>
        </div>
      </div>
      <button class="su-logout" @click="$emit('logout')">退出登录</button>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  items: { type: Array, default: () => [] },
  active: { type: String, default: '' },
  user: { type: String, default: '用户' },
  roleLabel: { type: String, default: '普通用户' },
  caption: { type: String, default: '导航' }
})

defineEmits(['select', 'logout'])

const initial = computed(() => (props.user || 'U').slice(0, 1).toUpperCase())
</script>
