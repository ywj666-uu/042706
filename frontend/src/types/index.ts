export interface User {
  id: number
  username: string
  email: string
  phone: string | null
  first_name: string
  last_name: string
  full_name: string
  avatar: string | null
  gender: string
  birth_date: string | null
  is_active: boolean
  is_staff: boolean
  is_superuser: boolean
  roles: Role[]
  created_at: string
  updated_at: string
}

export interface Role {
  id: number
  name: string
  code: string
  description: string
  is_active: boolean
  permissions?: Permission[]
  user_count?: number
  created_at: string
  updated_at: string
}

export interface Permission {
  id: number
  name: string
  code: string
  resource: string
  action: string
  description: string
  parent: number | null
  parent_name: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface PermissionTreeNode {
  id: number
  name: string
  code: string
  action: string
  description: string
  is_assigned?: boolean
}

export interface ResourcePermission {
  resource: string
  permissions: PermissionTreeNode[]
}

export interface RolePermissionDetail {
  role: {
    id: number
    name: string
    code: string
    description: string
    is_active: boolean
  }
  assigned_count: number
  total_permissions: number
  resource_tree: ResourcePermission[]
}

export interface UserRole {
  id: number
  user: number
  role: number
  user_info?: {
    id: number
    username: string
    email: string
    phone: string
  }
  role_info?: {
    id: number
    name: string
    code: string
  }
  created_at: string
}

export interface TokenResponse {
  access: string
  refresh: string
}

export interface UserPermissionsResponse {
  permissions: string[]
  roles: {
    id: number
    name: string
    code: string
  }[]
}

export interface ApiResponse<T = any> {
  code: number
  message: string
  data: T
}

export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
