import { request } from '@/utils/request'
import type { Role, Permission, PaginatedResponse, RolePermissionDetail, ResourcePermission } from '@/types'

export interface RoleListParams {
  page?: number
  page_size?: number
  is_active?: boolean
  search?: string
  ordering?: string
}

export interface PermissionListParams {
  page?: number
  page_size?: number
  is_active?: boolean
  resource?: string
  action?: string
  search?: string
}

export interface PermissionTreeResponse {
  total: number
  resources: ResourcePermission[]
}

export const roleApi = {
  getRoles(params?: RoleListParams): Promise<PaginatedResponse<Role>> {
    return request.get('/accounts/roles/', { params })
  },

  getRole(id: number): Promise<Role> {
    return request.get(`/accounts/roles/${id}/`)
  },

  createRole(data: {
    name: string
    code: string
    description?: string
    is_active?: boolean
    permission_ids?: number[]
  }): Promise<Role> {
    return request.post('/accounts/roles/', data)
  },

  updateRole(id: number, data: {
    name?: string
    description?: string
    is_active?: boolean
    permission_ids?: number[]
  }): Promise<Role> {
    return request.put(`/accounts/roles/${id}/`, data)
  },

  partialUpdateRole(id: number, data: Partial<Role> & { permission_ids?: number[] }): Promise<Role> {
    return request.patch(`/accounts/roles/${id}/`, data)
  },

  deleteRole(id: number): Promise<void> {
    return request.delete(`/accounts/roles/${id}/`)
  },

  getRolePermissionDetail(roleId: number): Promise<RolePermissionDetail> {
    return request.get(`/accounts/roles/${roleId}/permission-detail/`)
  },

  assignPermissionsToRole(roleId: number, permissionIds: number[]): Promise<{ message: string; assigned_count: number }> {
    return request.post(`/accounts/roles/${roleId}/assign-permissions/`, {
      permission_ids: permissionIds
    })
  }
}

export const permissionApi = {
  getPermissions(params?: PermissionListParams): Promise<PaginatedResponse<Permission>> {
    return request.get('/accounts/permissions/', { params })
  },

  getPermission(id: number): Promise<Permission> {
    return request.get(`/accounts/permissions/${id}/`)
  },

  getPermissionTree(): Promise<PermissionTreeResponse> {
    return request.get('/accounts/permissions/tree/')
  }
}
