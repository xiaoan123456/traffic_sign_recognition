<template>
  <div class="dash">
    <AppSidebar
      :items="navItems"
      :active="view"
      :user="username"
      role-label="普通用户"
      caption="用户工作台"
      @select="switchView"
      @logout="logout"
    />

    <div class="dash-main">
      <div class="dash-topline">
        <div>
          <div class="dash-title">{{ view === 'detect' ? '智能识别工作台' : '我的识别记录' }}</div>
          <div class="dash-crumb">普通用户 <span>/</span> <b>{{ view === 'detect' ? '实时识别' : '历史记录' }}</b></div>
        </div>
        <div class="dash-top-actions">
          <span class="badge-tech blue"><i class="dot"></i> 识别服务在线</span>
          <button v-if="view === 'history'" class="btn-tech ghost sm" :disabled="historyLoading" @click="loadHistory">刷新</button>
        </div>
      </div>

      <!-- ================= 识别工作台 ================= -->
      <div v-if="view === 'detect'" class="workspace">
        <!-- 参数面板 -->
        <section class="glass hoverable params-panel fade-up">
          <div class="panel-head">
            <div class="panel-title">识别参数 <span class="panel-sub">INPUT</span></div>
            <span class="tiny text-dim num">IMG · {{ imageMeta || '--' }}</span>
          </div>
          <div class="panel-body params-body">
            <div
              class="dropzone"
              :class="{ filled: !!imageSrc, dragging }"
              @click="pickFile"
              @dragover.prevent="dragging = true"
              @dragleave="dragging = false"
              @drop.prevent="onDrop"
            >
              <input ref="fileInput" type="file" accept="image/*" hidden @change="onFileChange" />
              <template v-if="!imageSrc">
                <div class="dz-icon">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5"/>
                    <path d="M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V15"/>
                  </svg>
                </div>
                <div class="dz-title">拖拽图片到此处，或点击选择</div>
                <div class="dz-sub">支持 JPG / PNG / WEBP · 单张不超过 10MB</div>
              </template>
              <template v-else>
                <div class="dz-icon ok">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                    <path d="m5 12.5 4.5 4.5L19 7.5"/>
                  </svg>
                </div>
                <div class="dz-title">{{ fileName }}</div>
                <div class="dz-sub">已载入 {{ imageMeta }} · 点击可重新选择</div>
              </template>
            </div>

            <div class="camera-bar">
              <template v-if="!cameraActive">
                <button class="btn-tech ghost cam-btn" @click="startCamera">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" width="15" height="15">
                    <path d="M23 7l-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/>
                  </svg>
                  开启摄像头
                </button>
                <span class="tiny text-dim">HTTPS 或 localhost 下可用</span>
              </template>
              <template v-else>
                <span class="badge-tech orange"><i class="dot"></i> 摄像头 LIVE</span>
                <button class="btn-tech danger sm" @click="stopCamera">关闭</button>
              </template>
            </div>

            <div class="field">
              <div class="field-top">
                <label>置信度阈值</label>
                <b class="num">{{ threshold }}<i>%</i></b>
              </div>
              <input
                v-model.number="threshold"
                type="range"
                class="range-tech"
                min="40"
                max="95"
                step="1"
                :style="{ '--fill': ((threshold - 40) / 55 * 100) + '%' }"
              />
              <div class="field-scale"><span>40</span><span>95</span></div>
            </div>

            <div class="field">
              <label class="form-label">识别模型</label>
              <select v-model="detectMode" class="form-select">
                <option v-for="m in MODEL_OPTIONS" :key="m.value" :value="m.value">{{ m.label }}</option>
              </select>
            </div>

            <div class="params-actions">
              <template v-if="cameraActive">
                <button class="btn-tech primary" :disabled="detecting" @click="detectFromCamera">
                  <span v-if="detecting" class="spin"></span>
                  <span>{{ detecting ? '识别中…' : '截图识别' }}</span>
                </button>
                <button
                  class="btn-tech"
                  :class="autoDetect ? 'orange' : 'ghost'"
                  :disabled="detecting"
                  @click="toggleAutoDetect"
                  title="定时 1 秒自动截图识别"
                >{{ autoDetect ? '停止实时' : '实时识别' }}</button>
              </template>
              <template v-else>
                <button class="btn-tech primary" :disabled="!imageSrc || detecting" @click="detect">
                  <span v-if="detecting" class="spin"></span>
                  <span>{{ detecting ? '识别中…' : '开始识别' }}</span>
                </button>
                <button class="btn-tech ghost" :disabled="detecting" @click="clearAll">清空输入</button>
              </template>
            </div>
            <div class="params-hint">视口支持滚轮缩放、按住拖拽平移、双击复位</div>
          </div>
        </section>

        <!-- 视口 -->
        <section class="glass viewport-panel fade-up">
          <div class="panel-head">
            <div class="panel-title">图像视口 <span class="panel-sub">VIEWPORT</span></div>
            <div class="viewport-tools">
              <span class="view-status" :class="status">{{ statusText }}</span>
              <button class="btn-icon" title="放大" @click="zoomBy(1.2)">+</button>
              <button class="btn-icon" title="缩小" @click="zoomBy(0.8)">−</button>
              <button class="btn-icon" title="重置视图" @click="resetView">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M3.5 12a8.5 8.5 0 1 0 2.8-6.3"/><path d="M3.5 4.5V9h4.5"/>
                </svg>
              </button>
            </div>
          </div>

          <div class="viewport">
            <div v-if="!imageSrc && !cameraActive" class="viewport-empty">
              <div class="ve-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">
                  <rect x="3" y="4.5" width="18" height="15" rx="2.5"/>
                  <circle cx="8.5" cy="9.5" r="1.6"/>
                  <path d="m4.5 17 5-5 4 4 3-2.6 3 3.1"/>
                </svg>
              </div>
              <div class="ve-title">尚未载入图像</div>
              <div class="ve-sub">上传图片或开启摄像头后，将在此实时预览并绘制识别标注</div>
            </div>

            <!-- 摄像头 LIVE 流 -->
            <div
              v-else-if="!imageSrc && cameraActive"
              ref="stage"
              class="stage camera-stage"
              @dblclick="resetView"
            >
              <div class="stage-inner" :style="stageStyle">
                <video
                  ref="videoRef"
                  class="camera-video"
                  autoplay
                  muted
                  playsinline
                  draggable="false"
                ></video>
                <div class="live-badge"><i class="dot"></i> LIVE</div>
                <div v-if="autoDetect" class="live-badge auto">实时识别中</div>
                <div v-if="detecting" class="scan-line"></div>
              </div>
            </div>

            <!-- 识别结果视图（图片 / 摄像头截图后） -->
            <div
              v-else
              ref="stage"
              class="stage"
              @wheel.prevent="onWheel"
              @pointerdown="onPointerDown"
              @pointermove="onPointerMove"
              @pointerup="onPointerUp"
              @pointerleave="onPointerUp"
              @dblclick="resetView"
            >
              <div class="stage-inner" :style="stageStyle">
                <img :src="imageSrc" alt="待识别图像" draggable="false" />
                <div v-if="result && !detecting" class="bbox" :class="{ low: isLowConfidence }">
                  <span class="corner tl"></span>
                  <span class="corner tr"></span>
                  <span class="corner bl"></span>
                  <span class="corner br"></span>
                  <div class="bbox-label">
                    <b>{{ result.sign_name }}</b>
                    <span class="num">{{ result.confidence }}</span>
                  </div>
                </div>
                <div v-if="detecting" class="scan-line"></div>
              </div>
            </div>

            <div v-if="detecting" class="viewport-loading">
              <div class="vl-card">
                <div class="skeleton" style="height: 10px; width: 62%"></div>
                <div class="skeleton" style="height: 10px; width: 88%"></div>
                <div class="skeleton" style="height: 10px; width: 46%"></div>
                <div class="vl-text">模型推理中，正在生成检测框…</div>
              </div>
            </div>

            <div class="viewport-hud">
              <span>ZOOM <b class="num">{{ Math.round(scale * 100) }}%</b></span>
              <span>IMG <b class="num">{{ imageMeta || '--' }}</b></span>
              <span>耗时 <b class="num">{{ elapsed ? elapsed + ' ms' : '--' }}</b></span>
            </div>
          </div>
        </section>

        <!-- 结果列表 -->
        <section class="glass results-panel fade-up">
          <div class="panel-head">
            <div class="panel-title">识别结果 <span class="panel-sub">TOP-3</span></div>
            <span v-if="result" class="badge-tech" :class="isLowConfidence ? 'orange' : 'green'">
              {{ isLowConfidence ? '低于阈值' : '通过阈值' }}
            </span>
          </div>
          <div class="panel-body results-body">
            <div v-if="detecting" class="skeleton-rows">
              <div class="skeleton" style="height: 34px"></div>
              <div class="skeleton" style="height: 34px"></div>
              <div class="skeleton" style="height: 34px"></div>
            </div>

            <table v-else-if="resultRows.length" class="table">
              <thead>
                <tr><th>路牌类别</th><th style="width: 120px">置信度</th><th style="width: 92px">判定</th></tr>
              </thead>
              <tbody>
                <tr v-for="(row, index) in resultRows" :key="row.label" :class="{ 'low-row': row.value < threshold }">
                  <td>
                    <span class="class-cell">
                      <i :class="{ primary: index === 0 }"></i>{{ row.label }}
                    </span>
                  </td>
                  <td class="num">{{ row.value.toFixed(2) }}%</td>
                  <td>
                    <span class="badge-tech" :class="row.value < threshold ? 'orange' : index === 0 ? 'green' : 'blue'">
                      {{ row.value < threshold ? '低置信' : index === 0 ? '主结果' : '候选' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>

            <div v-else class="empty-mini">识别完成后，这里会展示候选类别与置信度</div>
          </div>
        </section>

        <!-- 图表 -->
        <section class="glass chart-panel fade-up">
          <div class="panel-head">
            <div class="panel-title">置信度分布 <span class="panel-sub">DISTRIBUTION</span></div>
            <span class="tiny text-dim">阈值线 <b class="num text-orange">{{ threshold }}%</b></span>
          </div>
          <div class="chart-wrap">
            <canvas ref="chartCanvas"></canvas>
          </div>
        </section>

        <!-- 路牌释义（识别成功后才显示） -->
        <section
          v-if="result && !detecting && result.sign_info"
          class="glass sign-interpret-panel fade-up"
        >
          <div class="panel-head">
            <div class="panel-title">路牌释义 <span class="panel-sub">INTERPRETATION</span></div>
            <span class="badge-tech" :class="categoryBadgeClass(result.sign_info.category)">
              {{ result.sign_info.category || '—' }}
            </span>
          </div>
          <div class="sign-interpret-body">
            <div class="sign-hero">
              <div class="sign-code">{{ result.sign_info.sign_code }}</div>
              <div class="sign-name">{{ result.sign_info.sign_name }}</div>
              <div class="sign-priority">
                规则等级
                <span :class="['priority-pill', priorityClass(result.sign_info.rule_priority)]">
                  {{ result.sign_info.rule_priority || '低' }}
                </span>
              </div>
            </div>
            <div class="sign-meaning">
              <div class="sub-label">标志含义</div>
              <div class="meaning-text">{{ result.sign_info.meaning }}</div>
            </div>
            <div class="sign-rule">
              <div class="sub-label">交通规则</div>
              <ul class="rule-list">
                <li v-for="(line, idx) in splitRules(result.sign_info.traffic_rule)" :key="idx">{{ line }}</li>
              </ul>
            </div>
          </div>
        </section>
      </div>

      <!-- ================= 历史记录 ================= -->
      <section v-else class="glass history-panel fade-up">
        <div class="panel-head">
          <div class="panel-title">我的识别记录 <span class="panel-sub">{{ history.length }} RECORDS</span></div>
          <span class="tiny text-dim">仅展示当前账号的识别历史</span>
        </div>
        <div class="history-body">
          <div v-if="historyLoading" class="skeleton-rows">
            <div v-for="i in 5" :key="i" class="skeleton" style="height: 44px"></div>
          </div>

          <div v-else-if="!history.length" class="empty-mini tall">暂无识别记录，先去工作台上传一张路牌图片吧。</div>

          <div v-else class="table-wrap">
            <table class="table">
              <thead>
                <tr>
                  <th style="width: 76px">图像</th>
                  <th>识别结果</th>
                  <th style="width: 110px">置信度</th>
                  <th style="width: 130px">识别模式</th>
                  <th style="width: 170px">识别时间</th>
                  <th style="width: 90px">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in history" :key="item.id">
                  <td>
                    <img
                      v-if="item.img_base64"
                      :src="item.img_base64"
                      class="thumb"
                      alt="记录图像"
                      @click="previewImage = item.img_base64"
                    />
                  </td>
                  <td class="fw-600">{{ item.sign_name }}</td>
                  <td>
                    <span class="num" :class="confidenceNumber(item.confidence) < threshold ? 'text-orange' : ''">
                      {{ item.confidence }}
                    </span>
                  </td>
                  <td class="text-muted-2">{{ modeLabel(item.model_mode) }}</td>
                  <td class="text-muted-2 num tiny">{{ formatTime(item.recognize_time) }}</td>
                  <td>
                    <button class="btn-tech danger sm" @click="askDeleteHistory(item)">删除</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- 底部状态栏 -->
      <div class="statusbar">
        <span class="sb-item"><i class="dot"></i> 系统运行正常</span>
        <span class="sb-item">识别引擎 <b>{{ currentEngine }}</b></span>
        <span class="sb-item">当前用户 <b>{{ username }}</b></span>
        <span class="spacer"></span>
        <span class="sb-item">识别耗时 <b>{{ elapsed ? elapsed + ' ms' : '--' }}</b></span>
        <span class="sb-item">{{ clock }}</span>
      </div>
    </div>

    <ConfirmModal
      :show="!!deleteTarget"
      title="删除识别记录"
      :message="deleteTarget ? `确定删除「${deleteTarget.sign_name}」这条记录吗？` : ''"
      hint="删除后不可恢复，历史统计将同步更新。"
      @close="deleteTarget = null"
      @confirm="confirmDeleteHistory"
    />

    <teleport to="body">
      <div v-if="previewImage" class="modal-mask" @click.self="previewImage = ''">
        <div class="modal-card lg preview-card">
          <div class="modal-head">
            <div class="modal-title">记录图像预览</div>
            <button class="modal-close" @click="previewImage = ''">✕</button>
          </div>
          <div class="preview-body">
            <img :src="previewImage" alt="记录图像预览" />
          </div>
        </div>
      </div>
    </teleport>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  LinearScale,
  Tooltip
} from 'chart.js'
import AppSidebar from '../../components/AppSidebar.vue'
import ConfirmModal from '../../components/ConfirmModal.vue'
import api, { errorMessage } from '../../api/request'
import { MODEL_OPTIONS, modeLabel } from '../../constants/models'
import { toast } from '../../composables/useToast'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip)

const route = useRoute()
const router = useRouter()
const username = localStorage.getItem('username') || '用户'

const navItems = [
  { key: 'detect', label: '首页识别', icon: 'home' },
  { key: 'history', label: '我的识别历史', icon: 'history' }
]

const view = ref(route.query.view === 'history' ? 'history' : 'detect')

/* ---------- 识别状态 ---------- */
const fileInput = ref(null)
const imageSrc = ref('')
const fileName = ref('')
const imageMeta = ref('')
const threshold = ref(75)
const detectMode = ref('finetune')
const detecting = ref(false)
const status = ref('idle')
const result = ref(null)
const elapsed = ref(0)
const dragging = ref(false)

/* ---------- 摄像头 ---------- */
const cameraActive = ref(false)
const cameraStream = ref(null)
const videoRef = ref(null)
const autoDetect = ref(false)
let autoDetectTimer = null
let autoDetectBusy = false

async function startCamera() {
  if (cameraActive.value) return
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'environment' },
      audio: false
    })
    cameraStream.value = stream
    cameraActive.value = true
    autoDetect.value = false
    // video 元素在 DOM 更新后挂载流
    await nextTick()
    if (videoRef.value) {
      videoRef.value.srcObject = stream
      await videoRef.value.play().catch(() => {})
    }
    imageSrc.value = ''
    fileName.value = ''
    imageMeta.value = '摄像头 · LIVE'
    result.value = null
    resetView()
    updateChart()
    toast('摄像头已开启，点击"截图识别"进行识别', 'success', 2200)
  } catch (err) {
    console.error(err)
    toast('无法开启摄像头：' + (err?.message || err?.name || '权限被拒绝'), 'error', 3200)
  }
}

function stopCamera() {
  if (autoDetectTimer) { clearInterval(autoDetectTimer); autoDetectTimer = null }
  autoDetect.value = false
  autoDetectBusy = false
  if (cameraStream.value) {
    cameraStream.value.getTracks().forEach(t => t.stop())
    cameraStream.value = null
  }
  if (videoRef.value) videoRef.value.srcObject = null
  cameraActive.value = false
  if (imageMeta.value === '摄像头 · LIVE') imageMeta.value = ''
  toast('摄像头已关闭', 'info', 1400)
}

function snapshotFromCamera() {
  if (!cameraActive.value || !videoRef.value) return null
  const v = videoRef.value
  const w = v.videoWidth, h = v.videoHeight
  if (!w || !h) return null
  const maxSide = 1100
  const ratio = Math.min(1, maxSide / Math.max(w, h))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(w * ratio)
  canvas.height = Math.round(h * ratio)
  const ctx = canvas.getContext('2d')
  ctx.drawImage(v, 0, 0, canvas.width, canvas.height)
  return canvas.toDataURL('image/jpeg', 0.9)
}

async function detectFromCamera() {
  if (!cameraActive.value || detecting.value) return
  const shot = snapshotFromCamera()
  if (!shot) return
  imageSrc.value = shot
  fileName.value = 'camera-frame.jpg'
  await detect()
}

function toggleAutoDetect() {
  if (!cameraActive.value) return
  autoDetect.value = !autoDetect.value
  if (autoDetect.value) {
    autoDetectBusy = false
    toast('已开启实时识别（每 1 秒）', 'success', 1600)
    autoDetectTimer = setInterval(async () => {
      if (!cameraActive.value || !autoDetect.value) return
      if (autoDetectBusy || detecting.value) return
      autoDetectBusy = true
      try {
        await detectFromCamera()
      } finally {
        autoDetectBusy = false
      }
    }, 1000)
  } else {
    if (autoDetectTimer) { clearInterval(autoDetectTimer); autoDetectTimer = null }
    toast('已停止实时识别', 'info', 1400)
  }
}

const statusText = computed(() => ({ idle: '空闲', detecting: '识别中', done: '识别完成' }[status.value] || '空闲'))

const currentEngine = computed(() => {
  const m = MODEL_OPTIONS.find(o => o.value === detectMode.value)
  if (!m) return 'ResNet50'
  if (m.value === 'ensemble') return 'Ensemble (T+S)'
  if (m.value === 'teacher') return 'CNN-Teacher'
  if (m.value === 'student') return 'CNN-Student'
  return 'ResNet50'
})

const confidenceNumber = value => Number.parseFloat(String(value).replace('%', '')) || 0
const isLowConfidence = computed(() => !!result.value && confidenceNumber(result.value.confidence) < threshold.value)

const resultRows = computed(() => {
  if (!result.value || !Array.isArray(result.value.probabilities)) return []
  return [...result.value.probabilities].sort((a, b) => b.value - a.value).slice(0, 3)
})

/* ---------- 视口缩放 / 平移 ---------- */
const stage = ref(null)
const scale = ref(1)
const tx = ref(0)
const ty = ref(0)
let dragStart = null

const stageStyle = computed(() => ({
  transform: `translate(${tx.value}px, ${ty.value}px) scale(${scale.value})`
}))

function zoomBy(factor) {
  if (!imageSrc.value) return
  scale.value = Math.min(5, Math.max(0.55, scale.value * factor))
}

function onWheel(event) {
  if (!imageSrc.value) return
  zoomBy(event.deltaY < 0 ? 1.12 : 0.89)
}

function onPointerDown(event) {
  if (!imageSrc.value) return
  dragStart = { x: event.clientX, y: event.clientY, tx: tx.value, ty: ty.value }
  if (stage.value && stage.value.setPointerCapture) stage.value.setPointerCapture(event.pointerId)
}

function onPointerMove(event) {
  if (!dragStart) return
  tx.value = dragStart.tx + (event.clientX - dragStart.x)
  ty.value = dragStart.ty + (event.clientY - dragStart.y)
}

function onPointerUp() {
  dragStart = null
}

function resetView() {
  scale.value = 1
  tx.value = 0
  ty.value = 0
}

/* ---------- 图片选择 ---------- */
function pickFile() {
  if (detecting.value) return
  fileInput.value?.click()
}

function onFileChange(event) {
  const file = event.target.files?.[0]
  if (file) handleFile(file)
  event.target.value = ''
}

function onDrop(event) {
  dragging.value = false
  const file = event.dataTransfer?.files?.[0]
  if (file) handleFile(file)
}

function handleFile(file) {
  if (!file.type.startsWith('image/')) {
    toast('请选择图片文件', 'warn')
    return
  }
  if (file.size > 10 * 1024 * 1024) {
    toast('图片不能超过 10MB', 'warn')
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    const image = new Image()
    image.onload = () => {
      const maxSide = 1100
      const ratio = Math.min(1, maxSide / Math.max(image.width, image.height))
      const canvas = document.createElement('canvas')
      canvas.width = Math.round(image.width * ratio)
      canvas.height = Math.round(image.height * ratio)
      canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height)

      imageSrc.value = canvas.toDataURL('image/jpeg', 0.9)
      fileName.value = file.name
      imageMeta.value = `${image.width} × ${image.height}`
      result.value = null
      elapsed.value = 0
      status.value = 'idle'
      resetView()
      updateChart()
      toast('图像已载入，可开始识别', 'success', 1600)
    }
    image.onerror = () => toast('图片读取失败，请更换图片', 'error')
    image.src = reader.result
  }
  reader.onerror = () => toast('图片读取失败，请更换图片', 'error')
  reader.readAsDataURL(file)
}

function clearAll() {
  imageSrc.value = ''
  fileName.value = ''
  imageMeta.value = ''
  result.value = null
  elapsed.value = 0
  status.value = 'idle'
  resetView()
  updateChart()
  toast('输入已清空', 'info', 1400)
}

/* ---------- 识别 ---------- */
async function detect() {
  if (!imageSrc.value || detecting.value) return
  detecting.value = true
  status.value = 'detecting'
  result.value = null
  const start = performance.now()

  try {
    const data = await api.post('/detect', {
      img_base64: imageSrc.value,
      mode: detectMode.value
    })
    result.value = data
    status.value = 'done'
    elapsed.value = Math.round(performance.now() - start)
    updateChart()
    if (isLowConfidence.value) {
      toast(`识别完成：${data.sign_name}，置信度低于阈值，请复核`, 'warn', 3000)
    } else {
      toast(`识别完成：${data.sign_name}（${data.confidence}）`, 'success')
    }
  } catch (err) {
    status.value = 'idle'
    toast(errorMessage(err, '识别失败'), 'error')
  } finally {
    detecting.value = false
  }
}

/* ---------- 图表 ---------- */
const chartCanvas = ref(null)
let chart = null
const chartLabels = ['限速50', '禁止通行', '直行', '左转', '注意行人', '其他物体']

const thresholdPlugin = {
  id: 'thresholdLine',
  afterDatasetsDraw(target, args, options) {
    if (!options || options.value == null) return
    const { ctx, chartArea, scales } = target
    const y = scales.y.getPixelForValue(options.value)
    ctx.save()
    ctx.setLineDash([4, 4])
    ctx.strokeStyle = 'rgba(255, 120, 0, 0.65)'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(chartArea.left, y)
    ctx.lineTo(chartArea.right, y)
    ctx.stroke()
    ctx.setLineDash([])
    ctx.fillStyle = 'rgba(255, 148, 64, 0.9)'
    ctx.font = '10px ui-monospace, monospace'
    ctx.fillText(`阈值 ${options.value}%`, chartArea.right - 62, y - 5)
    ctx.restore()
  }
}

function ensureChart() {
  if (!chartCanvas.value) return
  if (chart) {
    chart.resize()
    return
  }
  const ctx = chartCanvas.value.getContext('2d')
  chart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: chartLabels,
      datasets: [{
        data: chartLabels.map(() => 0),
        backgroundColor: chartLabels.map(() => 'rgba(22,119,255,0.28)'),
        borderRadius: 4,
        borderSkipped: false,
        barPercentage: 0.55,
        categoryPercentage: 0.72
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 550, easing: 'easeOutQuart' },
      layout: { padding: { top: 16, right: 6, left: 2, bottom: 0 } },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: 'rgba(10,17,27,0.94)',
          borderColor: 'rgba(22,119,255,0.35)',
          borderWidth: 1,
          padding: 9,
          titleColor: '#e8f0fb',
          bodyColor: '#9fb4cc',
          displayColors: false,
          callbacks: {
            label: item => `置信度 ${Number(item.parsed.y).toFixed(2)}%`
          }
        },
        thresholdLine: { value: threshold.value }
      },
      scales: {
        x: {
          grid: { display: false },
          border: { color: 'rgba(130,160,200,0.15)' },
          ticks: { color: '#8496ad', font: { size: 10 }, maxRotation: 0 }
        },
        y: {
          min: 0,
          max: 100,
          grid: { color: 'rgba(130,160,200,0.08)', borderDash: [3, 4] },
          border: { display: false },
          ticks: {
            color: '#5d6d82',
            font: { size: 10 },
            stepSize: 25,
            callback: value => `${value}%`
          }
        }
      }
    },
    plugins: [thresholdPlugin]
  })
}

function updateChart() {
  if (!chart) return
  const probabilities = result.value?.probabilities || []
  const top = result.value?.sign_name
  const values = chartLabels.map(label => {
    const hit = probabilities.find(item => item.label === label)
    return hit ? hit.value : 0
  })
  chart.data.datasets[0].data = values
  chart.data.datasets[0].backgroundColor = chartLabels.map((label, index) => {
    if (values[index] > 0 && values[index] < threshold.value) return 'rgba(255,120,0,0.6)'
    return label === top ? '#1677ff' : 'rgba(22,119,255,0.26)'
  })
  chart.options.plugins.thresholdLine.value = threshold.value
  chart.update()
}

watch(threshold, () => updateChart())

/* ---------- 释义辅助 ---------- */
function splitRules(text) {
  if (!text) return []
  return text.split('\n').map(s => s.trim()).filter(Boolean)
}
function categoryBadgeClass(cat) {
  if (!cat) return ''
  if (cat.includes('警告')) return 'orange'
  if (cat.includes('禁令')) return 'danger'
  if (cat.includes('指示')) return 'blue'
  return ''
}
function priorityClass(level) {
  if (level === '高') return 'high'
  if (level === '中') return 'mid'
  return 'low'
}

/* ---------- 历史记录 ---------- */
const history = ref([])
const historyLoading = ref(false)
const deleteTarget = ref(null)
const previewImage = ref('')

function formatTime(value) {
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}

async function loadHistory() {
  historyLoading.value = true
  try {
    history.value = await api.get('/my_records')
  } catch (err) {
    toast(errorMessage(err, '加载记录失败'), 'error')
  } finally {
    historyLoading.value = false
  }
}

function askDeleteHistory(item) {
  deleteTarget.value = item
}

async function confirmDeleteHistory() {
  const target = deleteTarget.value
  if (!target) return
  try {
    await api.delete(`/my_records/${target.id}`)
    deleteTarget.value = null
    toast('记录已删除', 'success')
    await loadHistory()
  } catch (err) {
    toast(errorMessage(err, '删除失败'), 'error')
  }
}

/* ---------- 导航与生命周期 ---------- */
function switchView(key) {
  view.value = key
  router.replace({ path: '/user/index', query: key === 'history' ? { view: 'history' } : {} })
  if (key === 'history') {
    loadHistory()
  } else {
    nextTick(ensureChart)
  }
}

function logout() {
  localStorage.clear()
  router.replace('/login')
}

const clock = ref('')
let clockTimer = null
function tickClock() {
  const now = new Date()
  clock.value = now.toLocaleTimeString('zh-CN', { hour12: false })
}

watch(() => route.query.view, value => {
  const next = value === 'history' ? 'history' : 'detect'
  if (next !== view.value) {
    view.value = next
    if (next === 'history') loadHistory()
    else nextTick(ensureChart)
  }
})

onMounted(() => {
  tickClock()
  clockTimer = setInterval(tickClock, 1000)
  if (view.value === 'history') loadHistory()
  else nextTick(ensureChart)
})

onBeforeUnmount(() => {
  clearInterval(clockTimer)
  stopCamera()
  if (chart) {
    chart.destroy()
    chart = null
  }
})
</script>

<style scoped>
.workspace {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 336px minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr) auto;
  grid-auto-rows: 0;
  gap: 12px;
  overflow-y: auto;
  overflow-x: hidden;
  padding-right: 2px;
}
.params-panel { grid-column: 1; grid-row: 1; display: flex; flex-direction: column; min-height: 0; }
.viewport-panel { grid-column: 2; grid-row: 1; display: flex; flex-direction: column; min-height: 0; }
.results-panel { grid-column: 1; grid-row: 2; display: flex; flex-direction: column; min-height: 0; }
.chart-panel { grid-column: 2; grid-row: 2; display: flex; flex-direction: column; min-height: 0; }
.sign-interpret-panel {
  grid-column: 1 / -1;
  grid-row: 3 / auto;
  display: flex;
  flex-direction: column;
}
.params-body { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; }

/* 上传区 */
.dropzone {
  position: relative;
  border: 1px dashed rgba(22, 119, 255, 0.32);
  border-radius: 11px;
  background: linear-gradient(160deg, rgba(22, 119, 255, 0.06), rgba(22, 119, 255, 0.015));
  padding: 18px 14px;
  text-align: center;
  cursor: pointer;
  transition: all 0.25s ease;
  margin-bottom: 14px;
}
.dropzone:hover, .dropzone.dragging {
  border-color: rgba(22, 119, 255, 0.65);
  background: rgba(22, 119, 255, 0.1);
  box-shadow: inset 0 0 30px rgba(22, 119, 255, 0.08), 0 0 20px -8px rgba(22, 119, 255, 0.5);
}
.dropzone.filled { border-style: solid; border-color: rgba(0, 180, 42, 0.35); background: rgba(0, 180, 42, 0.045); }
.dz-icon {
  width: 38px;
  height: 38px;
  margin: 0 auto 8px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  color: #6aa8ff;
  background: rgba(22, 119, 255, 0.1);
  border: 1px solid rgba(22, 119, 255, 0.28);
}
.dz-icon.ok { color: #4fd77a; background: rgba(0, 180, 42, 0.1); border-color: rgba(0, 180, 42, 0.3); }
.dz-icon svg { width: 19px; height: 19px; }
.dz-title { font-size: 12.5px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dz-sub { margin-top: 3px; font-size: 10px; color: var(--dim); }

.field { margin-bottom: 14px; }
.field-top { display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 8px; }
.field-top label { font-size: 11.5px; color: var(--muted); }
.field-top b { font-size: 16px; font-weight: 500; color: #4d9bff; }
.field-top b i { font-style: normal; font-size: 10px; margin-left: 1px; color: var(--dim); }
.field-scale { display: flex; justify-content: space-between; margin-top: 5px; font-size: 9px; color: var(--dim); font-family: var(--mono); }

.params-actions { display: flex; gap: 9px; margin-top: auto; padding-top: 4px; }
.params-actions .btn-tech.primary { flex: 1; }
.params-hint { margin-top: 9px; font-size: 9.5px; color: var(--dim); text-align: center; letter-spacing: 0.03em; }

/* 视口 */
.viewport-tools { display: flex; align-items: center; gap: 6px; }
.view-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 24px;
  padding: 0 9px;
  border-radius: 6px;
  font-size: 10px;
  letter-spacing: 0.05em;
  border: 1px solid rgba(130, 160, 200, 0.18);
  color: var(--muted);
  margin-right: 4px;
  white-space: nowrap;
  transition: all 0.25s ease;
}
.view-status i { width: 5px; height: 5px; border-radius: 50%; background: var(--dim); }
.view-status.detecting { color: #ffb066; border-color: rgba(255, 120, 0, 0.35); background: var(--orange-soft); }
.view-status.detecting i { background: var(--orange); animation: pulse 1.4s infinite; }
.view-status.done { color: #4fd77a; border-color: rgba(0, 180, 42, 0.3); background: var(--green-soft); }
.view-status.done i { background: var(--green); }

.viewport {
  position: relative;
  flex: 1;
  min-height: 0;
  overflow: hidden;
  background:
    radial-gradient(70% 70% at 50% 45%, rgba(22, 50, 80, 0.4), transparent 72%),
    linear-gradient(180deg, rgba(7, 12, 20, 0.2), rgba(5, 9, 15, 0.72));
}
.viewport::before {
  content: "";
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(22, 119, 255, 0.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(22, 119, 255, 0.05) 1px, transparent 1px);
  background-size: 32px 32px;
  mask-image: radial-gradient(ellipse at 50% 50%, #000 20%, transparent 78%);
  pointer-events: none;
}
.viewport-empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: var(--dim);
}
.ve-icon { width: 62px; height: 62px; opacity: 0.5; margin-bottom: 6px; }
.ve-icon svg { width: 100%; height: 100%; }
.ve-title { font-size: 13px; color: var(--muted); }
.ve-sub { font-size: 10.5px; color: var(--dim); }

.stage {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: grab;
  touch-action: none;
  overflow: hidden;
}
.stage:active { cursor: grabbing; }
.stage-inner {
  position: relative;
  max-width: calc(100% - 48px);
  max-height: calc(100% - 56px);
  transform-origin: center center;
  transition: transform 0.06s linear;
  will-change: transform;
  filter: drop-shadow(0 18px 40px rgba(0, 0, 0, 0.6));
}
.stage-inner img {
  display: block;
  max-width: 100%;
  max-height: 100%;
  border-radius: 5px;
  user-select: none;
  pointer-events: none;
}

.bbox {
  position: absolute;
  left: 21%;
  top: 22%;
  width: 58%;
  height: 56%;
  border: 1.5px solid rgba(22, 119, 255, 0.85);
  border-radius: 2px;
  box-shadow: 0 0 20px rgba(22, 119, 255, 0.35), inset 0 0 26px rgba(22, 119, 255, 0.09);
  animation: boxIn 0.32s cubic-bezier(0.2, 0.9, 0.3, 1) both;
}
@keyframes boxIn {
  from { opacity: 0; transform: scale(1.08); }
  to { opacity: 1; transform: scale(1); }
}
.bbox.low {
  border-color: rgba(255, 120, 0, 0.9);
  box-shadow: 0 0 20px rgba(255, 120, 0, 0.4), inset 0 0 26px rgba(255, 120, 0, 0.1);
}
.corner { position: absolute; width: 13px; height: 13px; border: 2px solid #1677ff; }
.bbox.low .corner { border-color: #ff7800; }
.corner.tl { left: -2px; top: -2px; border-right: 0; border-bottom: 0; }
.corner.tr { right: -2px; top: -2px; border-left: 0; border-bottom: 0; }
.corner.bl { left: -2px; bottom: -2px; border-right: 0; border-top: 0; }
.corner.br { right: -2px; bottom: -2px; border-left: 0; border-top: 0; }
.bbox-label {
  position: absolute;
  left: -1.5px;
  top: -27px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 3px 9px;
  border-radius: 4px;
  background: rgba(22, 119, 255, 0.92);
  color: #fff;
  font-size: 10.5px;
  white-space: nowrap;
  box-shadow: 0 6px 16px -6px rgba(22, 119, 255, 0.9);
}
.bbox.low .bbox-label { background: rgba(255, 120, 0, 0.94); box-shadow: 0 6px 16px -6px rgba(255, 120, 0, 0.9); }
.bbox-label b { font-weight: 600; }
.bbox-label .num { font-size: 10px; opacity: 0.9; }

.scan-line {
  position: absolute;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, rgba(22, 119, 255, 0.95), transparent);
  box-shadow: 0 0 18px rgba(22, 119, 255, 0.85);
  animation: scan 1.5s ease-in-out infinite;
}
@keyframes scan {
  0% { top: 6%; opacity: 0.2; }
  50% { opacity: 1; }
  100% { top: 94%; opacity: 0.2; }
}

.viewport-loading {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  background: rgba(6, 11, 18, 0.55);
  backdrop-filter: blur(3px);
}
.vl-card {
  width: 200px;
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: rgba(17, 26, 39, 0.85);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.vl-text { margin-top: 4px; font-size: 10px; color: var(--muted); text-align: center; letter-spacing: 0.04em; }

.viewport-hud {
  position: absolute;
  left: 12px;
  bottom: 10px;
  display: flex;
  gap: 14px;
  font-family: var(--mono);
  font-size: 9px;
  color: var(--dim);
  letter-spacing: 0.06em;
  pointer-events: none;
}
.viewport-hud b { color: var(--muted); font-weight: 400; }

/* 结果 */
.results-body { flex: 1; min-height: 0; overflow-y: auto; padding-top: 4px; }
.class-cell { display: inline-flex; align-items: center; gap: 8px; font-weight: 500; white-space: nowrap; }
.class-cell i { width: 6px; height: 6px; border-radius: 2px; background: rgba(130, 160, 200, 0.35); }
.class-cell i.primary { background: var(--blue); box-shadow: 0 0 9px rgba(22, 119, 255, 0.8); }
.low-row td { background: rgba(255, 120, 0, 0.035); }
.empty-mini {
  height: 100%;
  min-height: 76px;
  display: grid;
  place-items: center;
  color: var(--dim);
  font-size: 11.5px;
}
.empty-mini.tall { min-height: 320px; }
.skeleton-rows { display: flex; flex-direction: column; gap: 9px; padding: 4px 0; }

/* 图表 */
.chart-wrap { flex: 1; min-height: 0; position: relative; padding: 6px 10px 8px; }
.chart-wrap canvas { width: 100% !important; height: 100% !important; }

/* 历史 */
.history-panel { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.history-body { flex: 1; min-height: 0; overflow: auto; padding: 4px 16px 12px; }
.table-wrap { width: 100%; }
.thumb {
  width: 52px;
  height: 52px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid rgba(130, 160, 200, 0.18);
  cursor: zoom-in;
  transition: transform 0.2s ease, border-color 0.2s ease;
}
.thumb:hover { transform: scale(1.06); border-color: rgba(22, 119, 255, 0.5); }
.preview-card { width: min(880px, calc(100vw - 64px)); }
.preview-body { padding: 14px; display: grid; place-items: center; max-height: 76vh; overflow: auto; }
.preview-body img { max-width: 100%; max-height: 72vh; border-radius: 8px; }

/* 摄像头入口 */
.camera-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  margin-bottom: 14px;
  border-radius: 9px;
  border: 1px dashed rgba(255, 120, 0, 0.35);
  background: linear-gradient(160deg, rgba(255, 120, 0, 0.05), rgba(255, 120, 0, 0.01));
}
.camera-bar .cam-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
}

/* 摄像头 LIVE 流 */
.camera-stage {
  background: #000;
}
.camera-video {
  display: block;
  max-width: 100%;
  max-height: 100%;
  border-radius: 5px;
  user-select: none;
  pointer-events: none;
  box-shadow: 0 0 30px rgba(255, 120, 0, 0.18) inset;
}
.live-badge {
  position: absolute;
  top: 10px;
  left: 10px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: 4px;
  background: rgba(0, 0, 0, 0.6);
  border: 1px solid rgba(255, 120, 0, 0.55);
  color: #ff9a4d;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.06em;
}
.live-badge i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #ff4d4f;
  animation: pulse 1.2s infinite;
}
.live-badge.auto { left: auto; right: 10px; border-color: rgba(0, 180, 42, 0.55); color: #6be08e; }
.live-badge.auto i { background: #00b42a; }

/* 路牌释义卡片 */
.sign-interpret-panel { }
.sign-interpret-body {
  display: grid;
  grid-template-columns: 240px 1fr 1.1fr;
  gap: 18px;
  padding: 14px 16px;
}
.sign-hero {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  border-radius: 10px;
  background: linear-gradient(135deg, rgba(22, 119, 255, 0.14), rgba(22, 119, 255, 0.03));
  border: 1px solid rgba(22, 119, 255, 0.28);
  box-shadow: 0 0 18px -10px rgba(22, 119, 255, 0.6);
  min-height: 100px;
}
.sign-code {
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 10.5px;
  color: #4d9bff;
  letter-spacing: 0.08em;
}
.sign-name {
  font-size: 20px;
  font-weight: 700;
  color: #e8f0fb;
  letter-spacing: 0.04em;
  text-shadow: 0 0 12px rgba(22, 119, 255, 0.35);
}
.sign-priority {
  margin-top: auto;
  font-size: 10.5px;
  color: var(--muted);
  display: flex;
  align-items: center;
  gap: 6px;
}
.priority-pill {
  font-size: 10px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 10px;
  letter-spacing: 0.05em;
}
.priority-pill.high { background: rgba(245, 34, 45, 0.18); color: #ff7875; border: 1px solid rgba(245, 34, 45, 0.4); }
.priority-pill.mid  { background: rgba(255, 120, 0, 0.18); color: #ffb066; border: 1px solid rgba(255, 120, 0, 0.4); }
.priority-pill.low  { background: rgba(0, 180, 42, 0.15); color: #6be08e; border: 1px solid rgba(0, 180, 42, 0.4); }

.sign-meaning, .sign-rule {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 10px;
  background: rgba(25, 34, 48, 0.45);
  border: 1px solid rgba(130, 160, 200, 0.15);
}
.sub-label {
  font-size: 10.5px;
  font-weight: 600;
  color: #7da3d4;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}
.meaning-text {
  font-size: 13px;
  color: #d7e4f5;
  line-height: 1.75;
  font-weight: 500;
}
.rule-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.rule-list li {
  position: relative;
  padding-left: 16px;
  font-size: 12px;
  color: #b3c5dc;
  line-height: 1.7;
}
.rule-list li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 9px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #1677ff;
  box-shadow: 0 0 8px rgba(22, 119, 255, 0.7);
}

@media (max-width: 1240px) {
  .workspace { grid-template-columns: 296px minmax(0, 1fr); }
}
@media (max-width: 1160px) {
  .workspace { grid-template-columns: 280px minmax(0, 1fr); }
  .panel-sub { display: none; }
  .viewport-tools .btn-icon { display: none; }
}
</style>
