import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import UserDashboard from '../views/user/UserDashboard.vue'
import AdminDashboard from '../views/admin/AdminDashboard.vue'

const routes = [
  { path: '/', redirect: '/login' },
  { path: '/login', component: Login },
  { path: '/user/index', component: UserDashboard },
  { path: '/user/record', redirect: { path: '/user/index', query: { view: 'history' } } },
  { path: '/admin/index', component: AdminDashboard },
  { path: '/admin/user', redirect: { path: '/admin/index', query: { view: 'users' } } },
  { path: '/admin/record', redirect: { path: '/admin/index', query: { view: 'records' } } },
  { path: '/admin/sign', redirect: { path: '/admin/index', query: { view: 'signs' } } },
  { path: '/:pathMatch(.*)*', redirect: '/' }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')
  const role = localStorage.getItem('role')

  if (to.path === '/login') {
    next()
    return
  }
  if (!token) {
    return next('/login')
  }
  if (to.path.startsWith('/admin') && role !== 'admin') {
    return next('/user/index')
  }
  next()
})

export default router
