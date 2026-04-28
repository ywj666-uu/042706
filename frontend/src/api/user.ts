import { request } from '@/utils/request'
import type { User, PaginatedResponse, Role, UserRole } from '@/types'

export interface UserListParams {
  page?: number
  page_size?: number
  is_active?: boolean
  search?: string
  ordering?: string
}

export const userApi = {
  getUsers(params?: UserListParams): Promise<PaginatedResponse<User>> {
    return request.get('/accounts/users/', { params })
  },

  getUser(id: number): Promise<User> {
    return request.get(`/accounts/users/${id}/`)
  },

  createUser(data: {
    username: string
    email?: string
    phone?: string
    password: string
    password_confirm: string
    first_name?: string
    last_name?: string
  }): Promise<User> {
    return request.post('/accounts/users/', data)
  },

  updateUser(id: number, data: Partial<User>): Promise<User> {
    return request.put(`/accounts/users/${id}/`, data)
  },

  partialUpdateUser(id: number, data: Partial<User>): Promise<User> {
    return request.patch(`/accounts/users/${id}/`, data)
  },

  deleteUser(id: number): Promise<void> {
    return request.delete(`/accounts/users/${id}/`)
  },

  assignRoles(user_id: number, role_ids: number[]): Promise<{ message: string; assigned_count: number }> {
    return request.post('/accounts/user-roles/assign-roles/', {
      user_id,
      role_ids
    })
  },

  getUserRoles(user_id: number): Promise<PaginatedResponse<UserRole>> {
    return request.get('/accounts/user-roles/', { params: { user: user_id } })
  }
}
