import { request } from '@/utils/request'
import type { TokenResponse, User, UserPermissionsResponse, PaginatedResponse } from '@/types'

export const authApi = {
  login(username: string, password: string): Promise<TokenResponse> {
    return request.post('/token/', { username, password })
  },

  refreshToken(refresh: string): Promise<{ access: string }> {
    return request.post('/token/refresh/', { refresh })
  },

  verifyToken(token: string): Promise<{ detail: string }> {
    return request.post('/token/verify/', { token })
  },

  getCurrentUser(): Promise<User> {
    return request.get('/accounts/users/current-user/')
  },

  getMyPermissions(): Promise<UserPermissionsResponse> {
    return request.get('/accounts/users/permissions/')
  },

  changePassword(old_password: string, new_password: string, new_password_confirm: string): Promise<{ message: string }> {
    return request.post('/accounts/users/change-password/', {
      old_password,
      new_password,
      new_password_confirm
    })
  }
}
