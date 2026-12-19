<template>
  <teleport to="body">
    <div v-if="show" class="modal-mask" @click.self="$emit('close')">
      <div class="modal-card sm">
        <div class="modal-head">
          <div class="modal-title">{{ title }}</div>
          <button class="modal-close" @click="$emit('close')">✕</button>
        </div>
        <div class="modal-body">
          <div class="d-flex gap-3 align-items-start">
            <div class="confirm-icon" :class="{ danger }">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">
                <path d="M12 8v5M12 16.5v.2"/>
                <path d="M10.3 3.9 2.7 17.2A2 2 0 0 0 4.4 20h15.2a2 2 0 0 0 1.7-2.8L13.7 3.9a2 2 0 0 0-3.4 0Z"/>
              </svg>
            </div>
            <div>
              <div class="fw-600 mb-1">{{ message }}</div>
              <div class="tiny text-muted-2">{{ hint }}</div>
            </div>
          </div>
        </div>
        <div class="modal-foot">
          <button class="btn-tech ghost sm" @click="$emit('close')">取消</button>
          <button class="btn-tech sm" :class="danger ? 'danger' : 'primary'" @click="$emit('confirm')">
            {{ confirmText }}
          </button>
        </div>
      </div>
    </div>
  </teleport>
</template>

<script setup>
defineProps({
  show: { type: Boolean, default: false },
  title: { type: String, default: '确认操作' },
  message: { type: String, default: '确定执行该操作吗？' },
  hint: { type: String, default: '该操作不可撤销，请谨慎确认。' },
  confirmText: { type: String, default: '确认删除' },
  danger: { type: Boolean, default: true }
})
defineEmits(['close', 'confirm'])
</script>

<style scoped>
.confirm-icon {
  width: 38px;
  height: 38px;
  flex: 0 0 auto;
  border-radius: 10px;
  display: grid;
  place-items: center;
  color: #ffa64d;
  background: rgba(255, 120, 0, 0.1);
  border: 1px solid rgba(255, 120, 0, 0.3);
}
.confirm-icon.danger {
  color: #ff8f90;
  background: rgba(255, 77, 79, 0.1);
  border-color: rgba(255, 77, 79, 0.3);
}
.confirm-icon svg { width: 19px; height: 19px; }
</style>
