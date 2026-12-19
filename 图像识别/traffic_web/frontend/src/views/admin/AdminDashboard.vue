<template>
  <div class="dash">
    <AppSidebar
      :items="navItems"
      :active="section"
      :user="username"
      role-label="系统管理员"
      caption="管理控制台"
      @select="switchSection"
      @logout="logout"
    />

    <div class="dash-main">
      <div class="dash-topline">
        <div>
          <div class="dash-title">{{ sectionMeta.title }}</div>
          <div class="dash-crumb">管理员 <span>/</span> <b>{{ sectionMeta.crumb }}</b></div>
        </div>
        <div class="dash-top-actions">
          <span class="badge-tech blue"><i class="dot"></i> 服务在线</span>
          <button v-if="section === 'signs'" class="btn-tech primary sm" @click="openSignModal()">+ 新增路牌</button>
          <button class="btn-tech ghost sm" :disabled="loading" @click="loadAll">刷新数据</button>
          <button class="btn-tech sm" @click="exportCsv">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M4 20h16"/>
            </svg>
            导出 CSV
          </button>
        </div>
      </div>

      <!-- ================= 系统总览 ================= -->
      <div v-if="section === 'overview'" class="admin-body fade-up">
        <div class="stat-grid">
          <div v-for="card in statCards" :key="card.key" class="glass hoverable stat-card">
            <div class="stat-top">
              <span class="stat-label">{{ card.label }}</span>
              <span class="stat-icon" :class="card.tone" v-html="card.icon"></span>
            </div>
            <div class="stat-value num">
              {{ card.key === 'avg' ? stats.avg.toFixed(1) : stats[card.key] }}
              <i v-if="card.suffix">{{ card.suffix }}</i>
            </div>
            <div class="stat-foot">{{ card.hint }}</div>
          </div>
        </div>

        <div class="section-line">
          <span>路牌类别识别统计</span>
          <span class="tiny text-dim">按累计识别次数排序</span>
        </div>

        <div class="class-grid">
          <div v-for="item in classStats" :key="item.label" class="glass class-card">
            <div class="cc-top">
              <span class="cc-name">{{ item.label }}</span>
              <b class="num">{{ item.count }}</b>
            </div>
            <div class="cc-bar"><i :style="{ width: item.percent + '%' }"></i></div>
            <div class="cc-foot tiny text-dim">占比 {{ item.share }}%</div>
          </div>
        </div>

        <div class="glass recent-panel">
          <div class="panel-head">
            <div class="panel-title">最近识别记录 <span class="panel-sub">LATEST</span></div>
            <button class="btn-tech ghost sm" @click="switchSection('records')">查看全部</button>
          </div>
          <div class="table-wrap">
            <table class="table">
              <thead>
                <tr><th style="width: 68px">图像</th><th>识别结果</th><th style="width: 110px">置信度</th><th style="width: 150px">用户 ID</th><th style="width: 180px">时间</th></tr>
              </thead>
              <tbody>
                <tr v-for="item in recentRecords" :key="item.id">
                  <td>
                    <img v-if="item.img_base64" :src="item.img_base64" class="thumb" alt="记录图像" @click="previewImage = item.img_base64" />
                  </td>
                  <td class="fw-600">{{ item.sign_name }}</td>
                  <td class="num" :class="confidence(item.confidence) < 75 ? 'text-orange' : ''">{{ item.confidence }}</td>
                  <td class="text-muted-2 num">UID-{{ item.user_id }}</td>
                  <td class="text-muted-2 num tiny">{{ formatTime(item.recognize_time) }}</td>
                </tr>
                <tr v-if="!recentRecords.length">
                  <td colspan="5"><div class="empty-mini">暂无识别记录</div></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- ================= 用户管理 ================= -->
      <section v-else-if="section === 'users'" class="glass section-panel fade-up">
        <div class="panel-head">
          <div class="panel-title">用户管理 <span class="panel-sub">{{ users.length }} USERS</span></div>
          <span class="tiny text-dim">启用 / 禁用账号将立即生效</span>
        </div>
        <div class="table-wrap">
          <div v-if="loading" class="loading-rows">
            <div v-for="i in 5" :key="i" class="skeleton" style="height: 42px"></div>
          </div>
          <table v-else class="table">
            <thead>
              <tr>
                <th style="width: 70px">ID</th>
                <th>账号</th>
                <th style="width: 110px">角色</th>
                <th style="width: 120px">识别次数</th>
                <th style="width: 110px">状态</th>
                <th style="width: 150px">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="user in users" :key="user.id">
                <td class="num text-muted-2">#{{ user.id }}</td>
                <td>
                  <div class="user-cell">
                    <span class="mini-avatar">{{ user.username.slice(0, 1).toUpperCase() }}</span>
                    <div>
                      <div class="fw-600">{{ user.username }}</div>
                      <div class="tiny text-dim">{{ user.id === currentUid ? '当前登录账号' : '系统账号' }}</div>
                    </div>
                  </div>
                </td>
                <td>
                  <span class="badge-tech" :class="user.role === 'admin' ? 'blue' : 'gray'">
                    {{ user.role === 'admin' ? '管理员' : '普通用户' }}
                  </span>
                </td>
                <td class="num text-muted-2">{{ userRecordCount(user.id) }}</td>
                <td>
                  <span class="badge-tech" :class="user.is_active ? 'green' : 'red'">
                    {{ user.is_active ? '已启用' : '已禁用' }}
                  </span>
                </td>
                <td>
                  <button
                    class="btn-tech sm"
                    :class="user.is_active ? 'warn' : 'primary'"
                    :disabled="user.id === currentUid || busyUser === user.id"
                    @click="toggleUser(user)"
                  >
                    {{ busyUser === user.id ? '处理中…' : user.is_active ? '禁用账号' : '启用账号' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- ================= 全部识别记录 ================= -->
      <section v-else-if="section === 'records'" class="glass section-panel fade-up">
        <div class="panel-head">
          <div class="panel-title">全部识别记录 <span class="panel-sub">{{ records.length }} RECORDS</span></div>
          <span class="tiny text-dim">点击缩略图可查看原图</span>
        </div>
        <div class="table-wrap">
          <div v-if="loading" class="loading-rows">
            <div v-for="i in 6" :key="i" class="skeleton" style="height: 42px"></div>
          </div>
          <table v-else class="table">
            <thead>
              <tr>
                <th style="width: 70px">ID</th>
                <th style="width: 76px">图像</th>
                <th style="width: 100px">用户</th>
                <th>识别结果</th>
                <th style="width: 110px">置信度</th>
                <th style="width: 120px">识别模式</th>
                <th style="width: 170px">时间</th>
                <th style="width: 80px">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in records" :key="item.id">
                <td class="num text-muted-2">#{{ item.id }}</td>
                <td>
                  <img v-if="item.img_base64" :src="item.img_base64" class="thumb" alt="记录图像" @click="previewImage = item.img_base64" />
                </td>
                <td class="num text-muted-2">UID-{{ item.user_id }}</td>
                <td class="fw-600">{{ item.sign_name }}</td>
                <td>
                  <span class="num" :class="confidence(item.confidence) < 75 ? 'text-orange' : ''">{{ item.confidence }}</span>
                </td>
                <td class="text-muted-2">{{ modeLabel(item.model_mode) }}</td>
                <td class="text-muted-2 num tiny">{{ formatTime(item.recognize_time) }}</td>
                <td>
                  <button class="btn-tech danger sm" @click="askDeleteRecord(item)">删除</button>
                </td>
              </tr>
              <tr v-if="!records.length">
                <td colspan="8"><div class="empty-mini">暂无识别记录</div></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- ================= 路牌知识库 ================= -->
      <section v-else class="glass section-panel fade-up">
        <div class="panel-head">
          <div class="panel-title">路牌知识库 <span class="panel-sub">{{ signs.length }} ENTRIES</span></div>
          <button class="btn-tech primary sm" @click="openSignModal()">+ 新增路牌</button>
        </div>
        <div class="table-wrap">
          <div v-if="loading" class="loading-rows">
            <div v-for="i in 4" :key="i" class="skeleton" style="height: 48px"></div>
          </div>
          <table v-else class="table">
            <thead>
              <tr>
                <th style="width: 86px">示例图</th>
                <th style="width: 150px">路牌名称</th>
                <th style="width: 130px">编码</th>
                <th>说明</th>
                <th style="width: 150px">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="sign in signs" :key="sign.id">
                <td>
                  <img v-if="sign.example_image" :src="sign.example_image" class="thumb" alt="示例图" @click="previewImage = sign.example_image" />
                  <span v-else class="no-image">无图</span>
                </td>
                <td class="fw-600">{{ sign.sign_name }}</td>
                <td class="num text-muted-2">{{ sign.sign_code }}</td>
                <td class="text-muted-2 desc-cell">{{ sign.description }}</td>
                <td>
                  <div class="d-flex gap-2">
                    <button class="btn-tech sm" @click="openSignModal(sign)">编辑</button>
                    <button class="btn-tech danger sm" @click="askDeleteSign(sign)">删除</button>
                  </div>
                </td>
              </tr>
              <tr v-if="!signs.length">
                <td colspan="5"><div class="empty-mini tall">知识库为空，点击右上角新增第一条路牌信息。</div></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 底部状态栏 -->
      <div class="statusbar">
        <span class="sb-item"><i class="dot"></i> 系统运行正常</span>
        <span class="sb-item">识别引擎 <b>ResNet50</b></span>
        <span class="sb-item">管理员 <b>{{ username }}</b></span>
        <span class="spacer"></span>
        <span class="sb-item">用户 <b>{{ users.length }}</b></span>
        <span class="sb-item">记录 <b>{{ records.length }}</b></span>
        <span class="sb-item">{{ clock }}</span>
      </div>
    </div>

    <!-- 删除确认 -->
    <ConfirmModal
      :show="confirm.show"
      :title="confirm.title"
      :message="confirm.message"
      :hint="confirm.hint"
      @close="confirm.show = false"
      @confirm="runConfirm"
    />

    <!-- 路牌新增 / 编辑 -->
    <teleport to="body">
      <div v-if="signModal.show" class="modal-mask" @click.self="closeSignModal">
        <div class="modal-card lg">
          <div class="modal-head">
            <div class="modal-title">{{ signModal.id ? '编辑路牌信息' : '新增路牌信息' }}</div>
            <button class="modal-close" @click="closeSignModal">✕</button>
          </div>
          <div class="modal-body">
            <div class="sign-form">
              <div class="row g-3">
                <div class="col-6">
                  <label class="form-label">路牌名称 *</label>
                  <input v-model.trim="signModal.sign_name" class="form-control" placeholder="如：限速50（需与模型识别标签一致）" />
                </div>
                <div class="col-6">
                  <label class="form-label">路牌编码 *</label>
                  <input v-model.trim="signModal.sign_code" class="form-control" placeholder="如：GB 5-30" />
                </div>
                <div class="col-6">
                  <label class="form-label">标志类别</label>
                  <select v-model="signModal.category" class="form-select">
                    <option value="警告">警告标志</option>
                    <option value="指示">指示标志</option>
                    <option value="禁令">禁令标志</option>
                    <option value="其他">其他</option>
                  </select>
                </div>
                <div class="col-6">
                  <label class="form-label">规则等级</label>
                  <select v-model="signModal.rule_priority" class="form-select">
                    <option value="高">高（强制遵守，违者扣 12 分）</option>
                    <option value="中">中（常规约束，违者罚款扣分）</option>
                    <option value="低">低（提示性，建议遵守）</option>
                  </select>
                </div>
                <div class="col-12">
                  <label class="form-label">标志含义</label>
                  <input v-model.trim="signModal.meaning" class="form-control" placeholder="一句话说明这个路牌的含义" />
                </div>
                <div class="col-12">
                  <label class="form-label">交通规则</label>
                  <textarea v-model.trim="signModal.traffic_rule" class="form-control" rows="5" placeholder="按行填写，每行一条规则；前端会按换行自动分行展示"></textarea>
                </div>
                <div class="col-12">
                  <label class="form-label">备注说明</label>
                  <textarea v-model.trim="signModal.description" class="form-control" rows="2" placeholder="可选，补充其他参考信息"></textarea>
                </div>
                <div class="col-12">
                  <label class="form-label">示例预览图</label>
                  <div class="sign-upload" @click="signFileInput?.click()">
                    <img v-if="signModal.example_image" :src="signModal.example_image" alt="示例预览" />
                    <div v-else class="su-empty">
                      <span>+</span>
                      点击上传示例图（JPG / PNG）
                    </div>
                  </div>
                  <input ref="signFileInput" type="file" accept="image/*" hidden @change="onSignImage" />
                </div>
              </div>
            </div>
          </div>
          <div class="modal-foot">
            <button class="btn-tech ghost sm" @click="closeSignModal">取消</button>
            <button class="btn-tech primary sm" :disabled="savingSign" @click="saveSign">
              {{ savingSign ? '保存中…' : '保存' }}
            </button>
          </div>
        </div>
      </div>
    </teleport>

    <!-- 图像预览 -->
    <teleport to="body">
      <div v-if="previewImage" class="modal-mask" @click.self="previewImage = ''">
        <div class="modal-card lg preview-card">
          <div class="modal-head">
            <div class="modal-title">识别图像预览</div>
            <button class="modal-close" @click="previewImage = ''">✕</button>
          </div>
          <div class="preview-body">
            <img :src="previewImage" alt="识别图像预览" />
          </div>
        </div>
      </div>
    </teleport>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppSidebar from '../../components/AppSidebar.vue'
import ConfirmModal from '../../components/ConfirmModal.vue'
import api, { errorMessage } from '../../api/request'
import { modeLabel } from '../../constants/models'
import { toast } from '../../composables/useToast'

const route = useRoute()
const router = useRouter()
const username = localStorage.getItem('username') || 'admin'
const currentUid = Number(localStorage.getItem('uid') || 0)

const navItems = [
  { key: 'overview', label: '系统总览', icon: 'dashboard' },
  { key: 'users', label: '用户管理', icon: 'users' },
  { key: 'records', label: '全部识别记录', icon: 'records' },
  { key: 'signs', label: '路牌知识库', icon: 'book' }
]

const sectionMetaMap = {
  overview: { title: '系统总览', crumb: '数据概览' },
  users: { title: '用户管理', crumb: '账号与权限' },
  records: { title: '全部识别记录', crumb: '识别审计' },
  signs: { title: '路牌知识库', crumb: '知识库维护' }
}

const querySection = () => (['users', 'records', 'signs'].includes(route.query.view) ? route.query.view : 'overview')
const section = ref(querySection())
const sectionMeta = computed(() => sectionMetaMap[section.value] || sectionMetaMap.overview)

/* ---------- 数据 ---------- */
const users = ref([])
const records = ref([])
const signs = ref([])
const loading = ref(false)
const busyUser = ref(0)
const previewImage = ref('')

const classLabels = ['限速50', '禁止通行', '直行', '左转', '注意行人', '其他物体']

const confidence = value => Number.parseFloat(String(value).replace('%', '')) || 0

const todayKey = new Date().toDateString()
const targetStats = computed(() => {
  const total = records.value.length
  const avg = total
    ? records.value.reduce((sum, item) => sum + confidence(item.confidence), 0) / total
    : 0
  return {
    users: users.value.length,
    records: total,
    today: records.value.filter(item => new Date(item.recognize_time).toDateString() === todayKey).length,
    avg
  }
})

const stats = reactive({ users: 0, records: 0, today: 0, avg: 0 })
let statsRAF = null

function animateStats(target) {
  cancelAnimationFrame(statsRAF)
  const from = { ...stats }
  const start = performance.now()
  const duration = 760
  function step(now) {
    const k = Math.min(1, (now - start) / duration)
    const e = 1 - Math.pow(1 - k, 3)
    stats.users = Math.round(from.users + (target.users - from.users) * e)
    stats.records = Math.round(from.records + (target.records - from.records) * e)
    stats.today = Math.round(from.today + (target.today - from.today) * e)
    stats.avg = Number((from.avg + (target.avg - from.avg) * e).toFixed(1))
    if (k < 1) statsRAF = requestAnimationFrame(step)
  }
  statsRAF = requestAnimationFrame(step)
}

watch(targetStats, value => animateStats(value), { deep: true })

const statCards = computed(() => [
  {
    key: 'users',
    label: '总用户数',
    hint: '已注册系统账号',
    tone: 'blue',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8" r="3.2"/><path d="M3.5 20c0-3 2.5-5 5.5-5s5.5 2 5.5 5"/><path d="M16 5.4a3 3 0 0 1 0 5.4M17.5 15.4c2 .5 3.5 2.2 3.5 4.6"/></svg>'
  },
  {
    key: 'records',
    label: '总识别次数',
    hint: '累计完成推理任务',
    tone: 'blue',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4.5h14v15H5z"/><path d="M8.5 9h7M8.5 12.5h7M8.5 16h4.5"/></svg>'
  },
  {
    key: 'today',
    label: '今日识别',
    hint: '当日新增识别记录',
    tone: 'green',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 7v5l3 1.8"/><circle cx="12" cy="12" r="8.5"/></svg>'
  },
  {
    key: 'avg',
    label: '平均置信度',
    hint: '全部记录的平均水平',
    suffix: '%',
    tone: 'orange',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m4 16 5-5 3.5 3.5L20 7"/><path d="M15 7h5v5"/></svg>'
  }
])

const classStats = computed(() => {
  const counts = classLabels.map(label => ({
    label,
    count: records.value.filter(item => item.sign_name === label).length
  }))
  const max = Math.max(1, ...counts.map(item => item.count))
  const total = records.value.length || 1
  return counts
    .map(item => ({
      ...item,
      percent: Math.round((item.count / max) * 100),
      share: ((item.count / total) * 100).toFixed(1)
    }))
    .sort((a, b) => b.count - a.count)
})

const recentRecords = computed(() => records.value.slice(0, 5))

function userRecordCount(uid) {
  return records.value.filter(item => item.user_id === uid).length
}

function formatTime(value) {
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}

async function loadAll() {
  loading.value = true
  try {
    const [userData, recordData, signData] = await Promise.all([
      api.get('/admin/users'),
      api.get('/admin/records'),
      api.get('/admin/signs')
    ])
    users.value = userData
    records.value = recordData
    signs.value = signData
    animateStats(targetStats.value)
  } catch (err) {
    toast(errorMessage(err, '加载管理数据失败'), 'error')
  } finally {
    loading.value = false
  }
}

/* ---------- 用户状态 ---------- */
async function toggleUser(user) {
  if (user.id === currentUid) return
  busyUser.value = user.id
  try {
    const next = user.is_active ? 0 : 1
    const data = await api.put(`/admin/users/${user.id}`, null, { params: { active: next } })
    user.is_active = data.is_active
    toast(`账号「${user.username}」已${data.is_active ? '启用' : '禁用'}`, data.is_active ? 'success' : 'warn')
  } catch (err) {
    toast(errorMessage(err, '修改账号状态失败'), 'error')
  } finally {
    busyUser.value = 0
  }
}

/* ---------- 删除确认 ---------- */
const confirm = reactive({
  show: false,
  title: '',
  message: '',
  hint: ''
})
let confirmAction = null

function askConfirm({ title, message, hint, action }) {
  confirm.title = title
  confirm.message = message
  confirm.hint = hint || '该操作不可撤销，请谨慎确认。'
  confirmAction = action
  confirm.show = true
}

async function runConfirm() {
  const action = confirmAction
  confirm.show = false
  confirmAction = null
  if (action) await action()
}

function askDeleteRecord(item) {
  askConfirm({
    title: '删除识别记录',
    message: `确定删除记录 #${item.id}「${item.sign_name}」吗？`,
    action: async () => {
      try {
        await api.delete(`/admin/records/${item.id}`)
        toast('识别记录已删除', 'success')
        await loadAll()
      } catch (err) {
        toast(errorMessage(err, '删除失败'), 'error')
      }
    }
  })
}

function askDeleteSign(sign) {
  askConfirm({
    title: '删除路牌信息',
    message: `确定删除「${sign.sign_name}」吗？`,
    hint: '删除后知识库中将不再显示该路牌。',
    action: async () => {
      try {
        await api.delete(`/admin/signs/${sign.id}`)
        toast('路牌信息已删除', 'success')
        await loadAll()
      } catch (err) {
        toast(errorMessage(err, '删除失败'), 'error')
      }
    }
  })
}

/* ---------- 知识库 CRUD ---------- */
const signFileInput = ref(null)
const savingSign = ref(false)
const signModal = reactive({
  show: false,
  id: null,
  sign_name: '',
  sign_code: '',
  category: '其他',
  meaning: '',
  traffic_rule: '',
  rule_priority: '低',
  description: '',
  example_image: ''
})

function openSignModal(sign = null) {
  signModal.show = true
  signModal.id = sign?.id || null
  signModal.sign_name = sign?.sign_name || ''
  signModal.sign_code = sign?.sign_code || ''
  signModal.category = sign?.category || '其他'
  signModal.meaning = sign?.meaning || ''
  signModal.traffic_rule = sign?.traffic_rule || ''
  signModal.rule_priority = sign?.rule_priority || '低'
  signModal.description = sign?.description || ''
  signModal.example_image = sign?.example_image || ''
}

function closeSignModal() {
  signModal.show = false
}

function onSignImage(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  if (!file.type.startsWith('image/')) {
    toast('请选择图片文件', 'warn')
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    const image = new Image()
    image.onload = () => {
      const size = 640
      const ratio = Math.min(1, size / Math.max(image.width, image.height))
      const canvas = document.createElement('canvas')
      canvas.width = Math.round(image.width * ratio)
      canvas.height = Math.round(image.height * ratio)
      canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height)
      signModal.example_image = canvas.toDataURL('image/jpeg', 0.88)
    }
    image.src = reader.result
  }
  reader.readAsDataURL(file)
}

async function saveSign() {
  if (!signModal.sign_name || !signModal.sign_code) {
    toast('请填写路牌名称与编码', 'warn')
    return
  }
  savingSign.value = true
  const payload = {
    sign_name: signModal.sign_name,
    sign_code: signModal.sign_code,
    category: signModal.category || '其他',
    meaning: signModal.meaning || '',
    traffic_rule: signModal.traffic_rule || '',
    rule_priority: signModal.rule_priority || '低',
    description: signModal.description || '',
    example_image: signModal.example_image || null
  }
  try {
    if (signModal.id) {
      await api.put(`/admin/signs/${signModal.id}`, payload)
      toast('路牌信息已更新', 'success')
    } else {
      await api.post('/admin/sign', payload)
      toast('路牌信息已新增', 'success')
    }
    closeSignModal()
    await loadAll()
  } catch (err) {
    toast(errorMessage(err, '保存失败'), 'error')
  } finally {
    savingSign.value = false
  }
}

/* ---------- CSV 导出 ---------- */
function exportCsv() {
  if (!records.value.length) {
    toast('暂无可导出的识别记录', 'warn')
    return
  }
  const header = ['记录ID', '用户ID', '识别结果', '置信度', '识别模式', '识别时间']
  const rows = records.value.map(item => [
    item.id,
    item.user_id,
    item.sign_name,
    item.confidence,
    modeLabel(item.model_mode),
    formatTime(item.recognize_time)
  ])
  const csv = '\ufeff' + [header, ...rows]
    .map(row => row.map(cell => `"${String(cell).replace(/"/g, '""')}"`).join(','))
    .join('\r\n')
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = `traffic-records-${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  toast(`已导出 ${records.value.length} 条识别记录`, 'success')
}

/* ---------- 导航 ---------- */
function switchSection(key) {
  section.value = key
  router.replace({ path: '/admin/index', query: key === 'overview' ? {} : { view: key } })
}

function logout() {
  localStorage.clear()
  router.replace('/login')
}

watch(() => route.query.view, () => {
  section.value = querySection()
})

const clock = ref('')
let clockTimer = null
function tickClock() {
  clock.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
}

onMounted(() => {
  tickClock()
  clockTimer = setInterval(tickClock, 1000)
  loadAll()
})

onBeforeUnmount(() => {
  clearInterval(clockTimer)
  cancelAnimationFrame(statsRAF)
})
</script>

<style scoped>
.admin-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-right: 2px;
}

/* 总览 */
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  flex: 0 0 auto;
}
.stat-card { padding: 14px 16px 13px; }
.stat-top { display: flex; align-items: center; justify-content: space-between; }
.stat-label { font-size: 11px; color: var(--muted); letter-spacing: 0.05em; }
.stat-icon {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: #6aa8ff;
  background: rgba(22, 119, 255, 0.1);
  border: 1px solid rgba(22, 119, 255, 0.24);
}
.stat-icon svg { width: 16px; height: 16px; }
.stat-icon.green { color: #4fd77a; background: rgba(0, 180, 42, 0.08); border-color: rgba(0, 180, 42, 0.24); }
.stat-icon.orange { color: #ffa64d; background: rgba(255, 120, 0, 0.08); border-color: rgba(255, 120, 0, 0.24); }
.stat-value {
  margin-top: 10px;
  font-size: 27px;
  font-weight: 500;
  line-height: 1.1;
  color: #5aa2ff;
  text-shadow: 0 0 22px rgba(22, 119, 255, 0.35);
}
.stat-value i { font-style: normal; font-size: 12px; color: var(--muted); margin-left: 2px; }
.stat-foot { margin-top: 5px; font-size: 9.5px; color: var(--dim); }

.section-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 2px 0;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.05em;
}
.class-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; }
.class-card { padding: 11px 12px 12px; }
.cc-top { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; }
.cc-name { font-size: 11.5px; font-weight: 500; }
.cc-top b { font-size: 17px; font-weight: 500; color: #5aa2ff; }
.cc-bar { height: 4px; border-radius: 4px; background: rgba(255, 255, 255, 0.07); margin: 9px 0 6px; overflow: hidden; }
.cc-bar i {
  display: block;
  height: 100%;
  border-radius: 4px;
  background: linear-gradient(90deg, #1677ff, #55a3ff);
  box-shadow: 0 0 10px rgba(22, 119, 255, 0.6);
  transition: width 0.8s cubic-bezier(0.2, 0.8, 0.2, 1);
}

.recent-panel { flex: 0 0 auto; }

/* 表格区 */
.section-panel { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.table-wrap { flex: 1; min-height: 0; overflow: auto; padding: 4px 14px 10px; }
.loading-rows { display: flex; flex-direction: column; gap: 9px; padding: 10px 2px; }
.empty-mini {
  min-height: 80px;
  display: grid;
  place-items: center;
  color: var(--dim);
  font-size: 11.5px;
}
.empty-mini.tall { min-height: 260px; }

.thumb {
  width: 46px;
  height: 46px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid rgba(130, 160, 200, 0.18);
  cursor: zoom-in;
  transition: transform 0.2s ease, border-color 0.2s ease;
}
.thumb:hover { transform: scale(1.07); border-color: rgba(22, 119, 255, 0.5); }
.no-image {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 6px;
  border: 1px dashed rgba(130, 160, 200, 0.2);
  color: var(--dim);
  font-size: 9px;
}
.user-cell { display: flex; align-items: center; gap: 9px; }
.mini-avatar {
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  border-radius: 7px;
  display: grid;
  place-items: center;
  font-size: 11px;
  font-weight: 600;
  color: #cfe2ff;
  background: linear-gradient(145deg, rgba(22, 119, 255, 0.28), rgba(22, 119, 255, 0.06));
  border: 1px solid rgba(22, 119, 255, 0.3);
}
.desc-cell { max-width: 420px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* 弹窗内表单 */
.sign-form { padding: 2px; }
.sign-upload {
  border: 1px dashed rgba(22, 119, 255, 0.3);
  border-radius: 10px;
  background: rgba(22, 119, 255, 0.04);
  cursor: pointer;
  min-height: 104px;
  display: grid;
  place-items: center;
  overflow: hidden;
  transition: all 0.24s ease;
}
.sign-upload:hover { border-color: rgba(22, 119, 255, 0.6); background: rgba(22, 119, 255, 0.09); }
.sign-upload img { max-height: 180px; max-width: 100%; object-fit: contain; display: block; }
.su-empty { display: flex; align-items: center; gap: 8px; color: var(--dim); font-size: 11.5px; }
.su-empty span { font-size: 18px; color: #5aa2ff; }

.preview-card { width: min(880px, calc(100vw - 64px)); }
.preview-body { padding: 14px; display: grid; place-items: center; max-height: 76vh; overflow: auto; }
.preview-body img { max-width: 100%; max-height: 72vh; border-radius: 8px; }

@media (max-width: 1320px) {
  .stat-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .class-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
</style>
