import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useUserStore } from '@/store/user'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/login/index.vue'),
    meta: { title: '登录', requiresAuth: false }
  },
  {
    path: '/',
    redirect: '/dashboard',
    component: () => import('@/layouts/MainLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/dashboard/index.vue'),
        meta: { title: '仪表盘', icon: 'Odometer' }
      },
      {
        path: 'system',
        name: 'System',
        meta: { title: '系统管理', icon: 'Setting' },
        children: [
          {
            path: 'users',
            name: 'UserManagement',
            component: () => import('@/views/system/users/index.vue'),
            meta: { title: '用户管理', icon: 'User' }
          },
          {
            path: 'roles',
            name: 'RoleManagement',
            component: () => import('@/views/system/roles/index.vue'),
            meta: { title: '角色管理', icon: 'UserFilled' }
          },
          {
            path: 'role-permissions',
            name: 'RolePermissionConfig',
            component: () => import('@/views/system/role-permissions/index.vue'),
            meta: { title: '角色权限配置', icon: 'Key' }
          }
        ]
      },
      {
        path: 'ai-training',
        name: 'AITraining',
        meta: { title: 'AI训练', icon: 'VideoCamera' },
        children: [
          {
            path: 'exercises',
            name: 'ExerciseLibrary',
            component: () => import('@/views/ai-training/exercises/index.vue'),
            meta: { title: '动作库', icon: 'Collection' }
          },
          {
            path: 'sessions',
            name: 'TrainingSessions',
            component: () => import('@/views/ai-training/sessions/index.vue'),
            meta: { title: '训练记录', icon: 'Document' }
          },
          {
            path: 'realtime',
            name: 'RealtimeTraining',
            component: () => import('@/views/ai-training/realtime/index.vue'),
            meta: { title: '实时训练', icon: 'VideoPlay' }
          }
        ]
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach(async (to, _from, next) => {
  const userStore = useUserStore()
  
  document.title = (to.meta.title as string) || '健身房管理系统'
  
  if (to.meta.requiresAuth === false) {
    if (to.path === '/login' && userStore.isLoggedIn) {
      next('/dashboard')
      return
    }
    next()
    return
  }
  
  if (!userStore.isLoggedIn) {
    next('/login')
    return
  }
  
  if (!userStore.userInfo) {
    try {
      await userStore.fetchUserInfo()
    } catch {
      next('/login')
      return
    }
  }
  
  next()
})

export default router
