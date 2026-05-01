import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { User, UserPermissionsResponse } from '@/types'
import { authApi } from '@/api/auth'
import router from '@/router'

const ACCESS_TOKEN_KEY = 'gym_access_token'
const REFRESH_TOKEN_KEY = 'gym_refresh_token'
const USER_INFO_KEY = 'gym_user_info'

export const useUserStore = defineStore('user', () => {
  const accessToken = ref<string>(localStorage.getItem(ACCESS_TOKEN_KEY) || '')
  const refreshToken = ref<string>(localStorage.getItem(REFRESH_TOKEN_KEY) || '')
  const userInfo = ref<User | null>(null)
  const permissions = ref<string[]>([])
  const roles = ref<{ id: number; name: string; code: string }[]>([])

  const isLoggedIn = computed(() => !!accessToken.value)
  const isSuperAdmin = computed(() => userInfo.value?.is_superuser || false)
  const isStaff = computed(() => userInfo.value?.is_staff || false)

  function setTokens(access: string, refresh: string) {
    accessToken.value = access
    refreshToken.value = refresh
    localStorage.setItem(ACCESS_TOKEN_KEY, access)
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
  }

  function setUserInfo(user: User) {
    userInfo.value = user
    localStorage.setItem(USER_INFO_KEY, JSON.stringify(user))
  }

  function setUserPermissions(data: UserPermissionsResponse) {
    permissions.value = data.permissions
    roles.value = data.roles
  }

  function hasPermission(permissionCode: string): boolean {
    if (isSuperAdmin.value) return true
    return permissions.value.includes(permissionCode)
  }

  function hasAnyPermission(permissionCodes: string[]): boolean {
    if (isSuperAdmin.value) return true
    return permissionCodes.some(code => permissions.value.includes(code))
  }

  function hasAllPermissions(permissionCodes: string[]): boolean {
    if (isSuperAdmin.value) return true
    return permissionCodes.every(code => permissions.value.includes(code))
  }

  function hasRole(roleCode: string): boolean {
    if (isSuperAdmin.value) return true
    return roles.value.some(role => role.code === roleCode)
  }

  async function login(username: string, password: string): Promise<boolean> {
    try {
      const tokenData = await authApi.login(username, password)
      setTokens(tokenData.access, tokenData.refresh)
      
      const [user, permissionData] = await Promise.all([
        authApi.getCurrentUser(),
        authApi.getMyPermissions()
      ])
      
      setUserInfo(user)
      setUserPermissions(permissionData)
      
      return true
    } catch (error) {
      console.error('Login failed:', error)
      throw error
    }
  }

  async function fetchUserInfo(): Promise<void> {
    if (!accessToken.value) return
    
    try {
      const [user, permissionData] = await Promise.all([
        authApi.getCurrentUser(),
        authApi.getMyPermissions()
      ])
      
      setUserInfo(user)
      setUserPermissions(permissionData)
    } catch (error) {
      console.error('Failed to fetch user info:', error)
      logout()
    }
  }

  function logout(): void {
    accessToken.value = ''
    refreshToken.value = ''
    userInfo.value = null
    permissions.value = []
    roles.value = []
    
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
    localStorage.removeItem(USER_INFO_KEY)
    
    router.push('/login')
  }

  function initializeFromStorage(): void {
    const savedUser = localStorage.getItem(USER_INFO_KEY)
    if (savedUser) {
      try {
        userInfo.value = JSON.parse(savedUser)
      } catch {
        localStorage.removeItem(USER_INFO_KEY)
      }
    }
  }

  return {
    accessToken,
    refreshToken,
    userInfo,
    permissions,
    roles,
    isLoggedIn,
    isSuperAdmin,
    isStaff,
    setTokens,
    setUserInfo,
    setUserPermissions,
    hasPermission,
    hasAnyPermission,
    hasAllPermissions,
    hasRole,
    login,
    fetchUserInfo,
    logout,
    initializeFromStorage
  }
})
