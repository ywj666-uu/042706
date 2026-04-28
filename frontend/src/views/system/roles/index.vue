<template>
  <div class="role-management-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>角色管理</span>
          <el-button type="primary" @click="handleCreateRole">
            <el-icon><Plus /></el-icon>
            新建角色
          </el-button>
        </div>
      </template>

      <el-table :data="roles" v-loading="loading" stripe>
        <el-table-column prop="name" label="角色名称" width="150" />
        <el-table-column prop="code" label="角色代码" width="150" />
        <el-table-column prop="description" label="描述" min-width="200" />
        <el-table-column label="权限数量" width="100">
          <template #default="{ row }">
            <el-tag type="primary" size="small">
              {{ row.permissions?.length || 0 }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="用户数量" width="100">
          <template #default="{ row }">
            <el-tag type="info" size="small">
              {{ row.user_count || 0 }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? '激活' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="handleEditRole(row)">
              编辑
            </el-button>
            <el-button type="warning" link size="small" @click="handleConfigPermissions(row)">
              配置权限
            </el-button>
            <el-button type="danger" link size="small" @click="handleDeleteRole(row)" :disabled="row.user_count && row.user_count > 0">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[10, 20, 50, 100]"
        :total="pagination.total"
        layout="total, sizes, prev, pager, next, jumper"
        class="pagination"
        @size-change="loadRoles"
        @current-change="loadRoles"
      />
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
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { roleApi, type RoleListParams } from '@/api/permission'
import type { Role } from '@/types'

const router = useRouter()

const loading = ref(false)
const roles = ref<Role[]>([])

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0
})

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

async function loadRoles() {
  loading.value = true
  try {
    const params: RoleListParams = {
      page: pagination.page,
      page_size: pagination.pageSize
    }

    const res = await roleApi.getRoles(params)
    roles.value = res.results
    pagination.total = res.count
  } catch (error) {
    console.error('Failed to load roles:', error)
  } finally {
    loading.value = false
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

function handleEditRole(role: Role) {
  isEditMode.value = true
  roleForm.id = role.id
  roleForm.name = role.name
  roleForm.code = role.code
  roleForm.description = role.description || ''
  roleForm.is_active = role.is_active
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

async function handleDeleteRole(role: Role) {
  try {
    await ElMessageBox.confirm(`确定要删除角色 "${role.name}" 吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await roleApi.deleteRole(role.id)
    ElMessage.success('角色删除成功')
    await loadRoles()
  } catch (error: any) {
    if (error !== 'cancel') {
      console.error('Failed to delete role:', error)
    }
  }
}

function handleConfigPermissions(role: Role) {
  router.push(`/system/role-permissions?roleId=${role.id}`)
}

onMounted(() => {
  loadRoles()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>
