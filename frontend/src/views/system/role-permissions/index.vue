<template>
  <div class="role-permissions-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>角色权限配置</span>
          <el-button type="primary" @click="handleRefresh" :loading="loading">
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
        </div>
      </template>

      <el-row :gutter="20">
        <el-col :span="6">
          <div class="role-list-header">
            <span>角色列表</span>
            <el-button type="primary" size="small" @click="handleCreateRole">
              <el-icon><Plus /></el-icon>
              新建
            </el-button>
          </div>
          <div class="role-list">
            <div
              v-for="role in roles"
              :key="role.id"
              class="role-item"
              :class="{ active: selectedRole?.id === role.id }"
              @click="handleSelectRole(role)"
            >
              <div class="role-name">{{ role.name }}</div>
              <div class="role-meta">
                <el-tag size="small" :type="role.is_active ? 'success' : 'danger'">
                  {{ role.is_active ? '激活' : '禁用' }}
                </el-tag>
                <span class="permission-count">
                  {{ role.permissions?.length || 0 }} 权限
                </span>
              </div>
            </div>
          </div>
        </el-col>

        <el-col :span="18">
          <div v-if="selectedRole" class="permission-panel">
            <div class="panel-header">
              <div class="role-info">
                <h3>{{ selectedRole.name }}</h3>
                <el-tag size="small" :type="selectedRole.is_active ? 'success' : 'danger'">
                  {{ selectedRole.is_active ? '激活' : '禁用' }}
                </el-tag>
                <span class="code">{{ selectedRole.code }}</span>
              </div>
              <div class="panel-actions">
                <el-button size="small" @click="handleEditRole">
                  <el-icon><Edit /></el-icon>
                  编辑角色
                </el-button>
                <el-button type="primary" size="small" @click="handleSavePermissions" :loading="saving">
                  <el-icon><Check /></el-icon>
                  保存权限
                </el-button>
              </div>
            </div>

            <div class="permission-stats">
              <el-row :gutter="20">
                <el-col :span="8">
                  <el-statistic title="已分配权限" :value="selectedPermissionIds.length" />
                </el-col>
                <el-col :span="8">
                  <el-statistic title="总权限数" :value="totalPermissions" />
                </el-col>
                <el-col :span="8">
                  <el-statistic title="分配比例" :value="Math.round((selectedPermissionIds.length / totalPermissions) * 100)" suffix="%" />
                </el-col>
              </el-row>
            </div>

            <el-tabs v-model="activeTab">
              <el-tab-pane label="按资源分组" name="tree">
                <div class="permission-tree">
                  <el-collapse v-model="activeCollapseNames">
                    <el-collapse-item
                      v-for="resource in resourceTree"
                      :key="resource.resource"
                      :name="resource.resource"
                    >
                      <template #title>
                        <div class="resource-header">
                          <el-checkbox
                            :model-value="isResourceAllSelected(resource)"
                            :indeterminate="isResourceIndeterminate(resource)"
                            @change="(val: boolean) => handleResourceChange(resource, val)"
                          >
                            <span class="resource-name">{{ getResourceName(resource.resource) }}</span>
                          </el-checkbox>
                          <span class="resource-count">
                            ({{ getResourceSelectedCount(resource) }}/{{ resource.permissions.length }})
                          </span>
                        </div>
                      </template>
                      <div class="permission-items">
                        <el-checkbox
                          v-for="perm in resource.permissions"
                          :key="perm.id"
                          v-model="selectedPermissionIds"
                          :label="perm.id"
                          class="permission-checkbox"
                        >
                          <span class="permission-name">{{ perm.name }}</span>
                          <el-tag size="small" type="info">{{ perm.action }}</el-tag>
                          <span class="permission-code">{{ perm.code }}</span>
                        </el-checkbox>
                      </div>
                    </el-collapse-item>
                  </el-collapse>
                </div>
              </el-tab-pane>
              <el-tab-pane label="全部权限" name="list">
                <el-checkbox-group v-model="selectedPermissionIds">
                  <div class="permission-list">
                    <el-checkbox
                      v-for="perm in allPermissions"
                      :key="perm.id"
                      :label="perm.id"
                      class="permission-list-item"
                    >
                      <span class="permission-name">{{ perm.name }}</span>
                      <el-tag size="small" type="info">{{ perm.resource }}</el-tag>
                      <el-tag size="small">{{ perm.action }}</el-tag>
                    </el-checkbox>
                  </div>
                </el-checkbox-group>
              </el-tab-pane>
            </el-tabs>
          </div>
          <el-empty v-else description="请选择一个角色来配置权限" />
        </el-col>
      </el-row>
    </el-card>

    <el-dialog v-model="roleDialogVisible" :title="roleDialogTitle" width="500px">
      <el-form :model="roleForm" :rules="roleRules" ref="roleFormRef" label-width="100px">
        <el-form-item label="角色名称" prop="name">
          <el-input v-model="roleForm.name" placeholder="请输入角色名称" />
        </el-form-item>
        <el-form-item label="角色代码" prop="code">
          <el-input v-model="roleForm.code" placeholder="请输入角色代码（英文）" :disabled="isEditMode" />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input v-model="roleForm.description" type="textarea" :rows="3" placeholder="请输入角色描述" />
        </el-form-item>
        <el-form-item label="状态" prop="is_active">
          <el-radio-group v-model="roleForm.is_active">
            <el-radio :value="true">激活</el-radio>
            <el-radio :value="false">禁用</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="roleDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveRole" :loading="roleSaving">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { roleApi, permissionApi, type PermissionTreeResponse } from '@/api/permission'
import type { Role, PermissionTreeNode, ResourcePermission } from '@/types'

const loading = ref(false)
const saving = ref(false)
const roles = ref<Role[]>([])
const selectedRole = ref<Role | null>(null)
const selectedPermissionIds = ref<number[]>([])
const resourceTree = ref<ResourcePermission[]>([])
const allPermissions = ref<PermissionTreeNode[]>([])
const activeTab = ref('tree')
const activeCollapseNames = ref<string[]>([])

const roleDialogVisible = ref(false)
const roleSaving = ref(false)
const isEditMode = ref(false)
const roleFormRef = ref<FormInstance>()

const roleForm = reactive({
  id: 0,
  name: '',
  code: '',
  description: '',
  is_active: true
})

const roleRules: FormRules = {
  name: [{ required: true, message: '请输入角色名称', trigger: 'blur' }],
  code: [{ required: true, message: '请输入角色代码', trigger: 'blur' }]
}

const roleDialogTitle = computed(() => isEditMode.value ? '编辑角色' : '新建角色')

const totalPermissions = computed(() => {
  return resourceTree.value.reduce((sum, r) => sum + r.permissions.length, 0)
})

const resourceNames: Record<string, string> = {
  user: '用户管理',
  role: '角色管理',
  permission: '权限管理',
  member: '会员管理',
  coach: '教练管理',
  course: '课程管理',
  equipment: '器材管理',
  booking: '预约管理',
  finance: '财务管理',
  analytics: '数据分析',
  churn: '流失预测',
  system: '系统设置'
}

function getResourceName(resource: string): string {
  return resourceNames[resource] || resource
}

function isResourceAllSelected(resource: ResourcePermission): boolean {
  return resource.permissions.every(p => selectedPermissionIds.value.includes(p.id))
}

function isResourceIndeterminate(resource: ResourcePermission): boolean {
  const selected = resource.permissions.filter(p => selectedPermissionIds.value.includes(p.id))
  return selected.length > 0 && selected.length < resource.permissions.length
}

function getResourceSelectedCount(resource: ResourcePermission): number {
  return resource.permissions.filter(p => selectedPermissionIds.value.includes(p.id)).length
}

function handleResourceChange(resource: ResourcePermission, checked: boolean) {
  const ids = resource.permissions.map(p => p.id)
  if (checked) {
    ids.forEach(id => {
      if (!selectedPermissionIds.value.includes(id)) {
        selectedPermissionIds.value.push(id)
      }
    })
  } else {
    selectedPermissionIds.value = selectedPermissionIds.value.filter(id => !ids.includes(id))
  }
}

async function loadRoles() {
  loading.value = true
  try {
    const res = await roleApi.getRoles({ page_size: 100 })
    roles.value = res.results
  } catch (error) {
    console.error('Failed to load roles:', error)
  } finally {
    loading.value = false
  }
}

async function loadPermissions() {
  try {
    const res: PermissionTreeResponse = await permissionApi.getPermissionTree()
    resourceTree.value = res.resources
    activeCollapseNames.value = res.resources.map(r => r.resource)
    
    allPermissions.value = res.resources.flatMap(r => r.permissions)
  } catch (error) {
    console.error('Failed to load permissions:', error)
  }
}

async function handleSelectRole(role: Role) {
  selectedRole.value = role
  try {
    const detail = await roleApi.getRolePermissionDetail(role.id)
    selectedPermissionIds.value = detail.resource_tree.flatMap(r => 
      r.permissions.filter(p => p.is_assigned).map(p => p.id)
    )
  } catch (error) {
    console.error('Failed to load role permissions:', error)
  }
}

async function handleSavePermissions() {
  if (!selectedRole.value) return
  
  saving.value = true
  try {
    await roleApi.assignPermissionsToRole(selectedRole.value.id, selectedPermissionIds.value)
    ElMessage.success('权限保存成功')
    await loadRoles()
  } catch (error) {
    console.error('Failed to save permissions:', error)
  } finally {
    saving.value = false
  }
}

function handleCreateRole() {
  isEditMode.value = false
  roleForm.id = 0
  roleForm.name = ''
  roleForm.code = ''
  roleForm.description = ''
  roleForm.is_active = true
  roleDialogVisible.value = true
}

function handleEditRole() {
  if (!selectedRole.value) return
  
  isEditMode.value = true
  roleForm.id = selectedRole.value.id
  roleForm.name = selectedRole.value.name
  roleForm.code = selectedRole.value.code
  roleForm.description = selectedRole.value.description || ''
  roleForm.is_active = selectedRole.value.is_active
  roleDialogVisible.value = true
}

async function handleSaveRole() {
  if (!roleFormRef.value) return
  
  await roleFormRef.value.validate(async (valid) => {
    if (valid) {
      roleSaving.value = true
      try {
        if (isEditMode.value) {
          await roleApi.updateRole(roleForm.id, {
            name: roleForm.name,
            description: roleForm.description,
            is_active: roleForm.is_active
          })
          ElMessage.success('角色更新成功')
        } else {
          await roleApi.createRole({
            name: roleForm.name,
            code: roleForm.code,
            description: roleForm.description,
            is_active: roleForm.is_active
          })
          ElMessage.success('角色创建成功')
        }
        roleDialogVisible.value = false
        await loadRoles()
      } catch (error) {
        console.error('Failed to save role:', error)
      } finally {
        roleSaving.value = false
      }
    }
  })
}

async function handleRefresh() {
  await Promise.all([loadRoles(), loadPermissions()])
  if (selectedRole.value) {
    await handleSelectRole(selectedRole.value)
  }
}

onMounted(async () => {
  await Promise.all([loadRoles(), loadPermissions()])
})
</script>

<style scoped>
.role-permissions-container {
  height: 100%;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.role-list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  font-weight: 600;
}

.role-list {
  max-height: calc(100vh - 250px);
  overflow-y: auto;
}

.role-item {
  padding: 12px 16px;
  border-radius: 8px;
  cursor: pointer;
  margin-bottom: 8px;
  border: 1px solid #e4e7ed;
  transition: all 0.3s;
}

.role-item:hover {
  border-color: #409EFF;
  background-color: #ecf5ff;
}

.role-item.active {
  border-color: #409EFF;
  background-color: #409EFF;
  color: white;
}

.role-name {
  font-weight: 500;
  margin-bottom: 8px;
}

.role-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

.permission-count {
  font-size: 12px;
  color: #909399;
}

.role-item.active .permission-count {
  color: #d1d5db;
}

.permission-panel {
  height: 100%;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 15px;
  border-bottom: 1px solid #e4e7ed;
  margin-bottom: 20px;
}

.role-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.role-info h3 {
  margin: 0;
  font-size: 18px;
}

.code {
  color: #909399;
  font-size: 12px;
}

.panel-actions {
  display: flex;
  gap: 10px;
}

.permission-stats {
  padding: 20px;
  background-color: #f5f7fa;
  border-radius: 8px;
  margin-bottom: 20px;
}

.resource-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.resource-name {
  font-weight: 500;
}

.resource-count {
  margin-left: auto;
  font-size: 12px;
  color: #909399;
}

.permission-items {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  padding: 10px 0;
}

.permission-checkbox {
  min-width: 200px;
}

.permission-name {
  margin-right: 8px;
}

.permission-code {
  font-size: 12px;
  color: #909399;
  margin-left: 8px;
}

.permission-list {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}

.permission-list-item {
  min-width: 220px;
}

:deep(.el-collapse-item__header) {
  height: 48px;
  line-height: 48px;
}

:deep(.el-collapse-item__content) {
  padding-bottom: 0;
}
</style>
