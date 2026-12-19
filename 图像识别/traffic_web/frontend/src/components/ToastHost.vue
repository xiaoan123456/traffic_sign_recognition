<template>
  <div class="toast-stack">
    <transition-group name="toast-fade">
      <div v-for="item in toasts" :key="item.id" class="toast-item" :class="item.type">
        <i class="ti-dot"></i>
        <span>{{ item.message }}</span>
      </div>
    </transition-group>
  </div>
</template>

<script setup>
import { toasts } from '../composables/useToast'
</script>
