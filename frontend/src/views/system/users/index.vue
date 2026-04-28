<template>
  <div class="user-management-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>用户管理</span>
          <el-button type="primary" @click="handleCreateUser">
            <el-icon><Plus /></el-icon>
            新建用户
          </el-button>
        </div>
      </template>

      <el-form :inline="true" :model="searchForm" class="search-form">
        <el-form-item label="关键词">
          <el-input v-model="searchForm.search" placeholder="用户名/邮箱/手机号" clearable />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.is_active" placeholder="全部状态" clearable>
            <el-option label="激活" :value="true" />
            <el-option label="禁用" :value="false" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon>
            搜索
          </el-button>
          <el-button @click="handleReset">
            <el-icon><Refresh /></el-icon>
            重置
          </el-button>
        </el-form-item>
      </el-form>

      <el-table :data="users" v-loading="loading" stripe>
        <el-table-column prop="username" label="用户名" width="120" />
        <el-table-column prop="full_name" label="姓名" width="100" />
        <el-table-column prop="email" label="邮箱" width="180" />
        <el-table-column prop="phone" label="手机号" width="120" />
        <el-table-column label="性别" width="80">
          <template #default="{ row }">
            <span>{{ row.gender === 'M' ? '男' : row.gender === 'F' ? '女' : '其他' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="150">
          <template #default="{ row }">
            <el-tag v-for="role in row.roles" :key="role.id" size="small" class="mr-1">
              {{ role.name }}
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
            <el-button type="primary" link size="small" @click="handleEditUser(row)">
              编辑
            </el-button>
            <el-button type="warning" link size="small" @click="handleAssignRoles(row)">
              分配角色
            </el-button>
            <el-button type="danger" link size="small" @click="handleDeleteUser(row)">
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
        @size-change="loadUsers"
        @current-change="loadUsers"
      />
    </el-card>

    <el-dialog v-model="userDialogVisible" :title="userDialogTitle" width="600px">
      <el-form :model="userForm" :rules="userRules" ref="userFormRef" label-width="100px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="userForm.username" placeholder="请输入用户名" :disabled="isEditMode" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="userForm.email" placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item label="手机号" prop="phone">
          <el-input v-model="userForm.phone" placeholder="请输入手机号" />
        </el-form-item>
        <el-form-item label="姓名" prop="first_name">
          <el-row :gutter="10">
            <el-col :span="12">
              <el-input v-model="userForm.first_name" placeholder="姓" />
            </el-col>
            <el-col :span="12">
              <el-input v-model="userForm.last_name" placeholder="名" />
            </el-col>
          </el-row>
        </el-form-item>
        <el-form-item label="性别" prop="gender">
          <el-radio-group v-model="userForm.gender">
            <el-radio value="M">男</el-radio>
            <el-radio value="F">女</el-radio>
            <el-radio value="O">其他</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="状态" prop="is_active">
          <el-radio-group v-model="userForm.is_active">
            <el-radio :value="true">激活</el-radio>
            <el-radio :value="false">禁用</el-radio>
          </el-radio-group>
        </el-form-item>
        <template v-if="!isEditMode">
          <el-form-item label="密码" prop="password">
            <el-input v-model="userForm.password" type="password" show-password placeholder="请输入密码" />
          </el-form-item>
          <el-form-item label="确认密码" prop="password_confirm">
            <el-input v-model="userForm.password_confirm" type="password" show-password placeholder="请确认密码" />
          </el-form-item>
        </template>
      </el-form>
      <template #footer>
        <el-button @click="userDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveUser" :loading="userSaving">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="roleAssignVisible" title="分配角色" width="400px">
      <el-checkbox-group v-model="selectedRoleIds">
        <div class="role-checkboxes">
          <el-checkbox v-for="role in availableRoles" :key="role.id" :label="role.id">
            {{ role.name }}
            <span class="role-code">({{ role.code }})</span>
          </el-checkbox>
        </div>
      </el-checkbox-group>
      <template #footer>
        <el-button @click="roleAssignVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveRoleAssign" :loading="roleAssignSaving">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { userApi, type UserListParams } from '@/api/user'
import { roleApi } from '@/api/permission'
import type { User, Role } from '@/types'

const loading = ref(false)
const users = ref<User[]>([])
const availableRoles = ref<Role[]>([])

const searchForm = reactive({
  search: '',
  is_active: undefined as boolean | undefined
})

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0
})

const userDialogVisible = ref(false)
const userSaving = ref(false)
const isEditMode = ref(false)
const userFormRef = ref<FormInstance>()

const userForm = reactive({
  id: 0,
  username: '',
  email: '',
  phone: '',
  first_name: '',
  last_name: '',
  gender: 'M' as 'M' | 'F' | 'O',
  is_active: true,
  password: '',
  password_confirm: ''
})

const userRules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }]
}

const userDialogTitle = computed(() => isEditMode.value ? '编辑用户' : '新建用户')

const roleAssignVisible = ref(false)
const roleAssignSaving = ref(false)
const selectedUserId = ref<number>(0)
const selectedRoleIds = ref<number[]>([])

async function loadUsers() {
  loading.value = true
  try {
    const params: UserListParams = {
      page: pagination.page,
      page_size: pagination.pageSize
    }
    if (searchForm.search) params.search = searchForm.search
    if (searchForm.is_active !== undefined) params.is_active = searchForm.is_active

    const res = await userApi.getUsers(params)
    users.value = res.results
    pagination.total = res.count
  } catch (error) {
    console.error('Failed to load users:', error)
  } finally {
    loading.value = false
  }
}

async function loadRoles() {
  try {
    const res = await roleApi.getRoles({ page_size: 100 })
    availableRoles.value = res.results
  } catch (error) {
    console.error('Failed to load roles:', error)
  }
}

function handleSearch() {
  pagination.page = 1
  loadUsers()
}

function handleReset() {
  searchForm.search = ''
  searchForm.is_active = undefined
  pagination.page = 1
  loadUsers()
}

function handleCreateUser() {
  isEditMode.value = false
  userForm.id = 0
  userForm.username = ''
  userForm.email = ''
  userForm.phone = ''
  userForm.first_name = ''
  userForm.last_name = ''
  userForm.gender = 'M'
  userForm.is_active = true
  userForm.password = ''
  userForm.password_confirm = ''
  userDialogVisible.value = true
}

function handleEditUser(user: User) {
  isEditMode.value = true
  userForm.id = user.id
  userForm.username = user.username
  userForm.email = user.email || ''
  userForm.phone = user.phone || ''
  userForm.first_name = user.first_name || ''
  userForm.last_name = user.last_name || ''
  userForm.gender = user.gender as 'M' | 'F' | 'O'
  userForm.is_active = user.is_active
  userDialogVisible.value = true
}

async function handleSaveUser() {
  if (!userFormRef.value) return

  await userFormRef.value.validate(async (valid) => {
    if (valid) {
      userSaving.value = true
      try {
        if (isEditMode.value) {
          await userApi.updateUser(userForm.id, {
            email: userForm.email,
            phone: userForm.phone,
            first_name: userForm.first_name,
            last_name: userForm.last_name,
            gender: userForm.gender,
            is_active: userForm.is_active
          })
          ElMessage.success('用户更新成功')
        } else {
          await userApi.createUser({
            username: userForm.username,
            email: userForm.email || undefined,
            phone: userForm.phone || undefined,
            password: userForm.password,
            password_confirm: userForm.password_confirm,
            first_name: userForm.first_name || undefined,
            last_name: userForm.last_name || undefined
          })
          ElMessage.success('用户创建成功')
        }
        userDialogVisible.value = false
        await loadUsers()
      } catch (error) {
        console.error('Failed to save user:', error)
      } finally {
        userSaving.value = false
      }
    }
  })
}

async function handleDeleteUser(user: User) {
  try {
    await ElMessageBox.confirm(`确定要删除用户 "${user.username}" 吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await userApi.deleteUser(user.id)
    ElMessage.success('用户删除成功')
    await loadUsers()
  } catch (error: any) {
    if (error !== 'cancel') {
      console.error('Failed to delete user:', error)
    }
  }
}

function handleAssignRoles(user: User) {
  selectedUserId.value = user.id
  selectedRoleIds.value = user.roles?.map(r => r.id) || []
  roleAssignVisible.value = true
}

async function handleSaveRoleAssign() {
  roleAssignSaving.value = true
  try {
    await userApi.assignRoles(selectedUserId.value, selectedRoleIds.value)
    ElMessage.success('角色分配成功')
    roleAssignVisible.value = false
    await loadUsers()
  } catch (error) {
    console.error('Failed to assign roles:', error)
  } finally {
    roleAssignSaving.value = false
  }
}

onMounted(async () => {
  await Promise.all([loadUsers(), loadRoles()])
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.search-form {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.mr-1 {
  margin-right: 4px;
}

.role-checkboxes {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.role-code {
  color: #909399;
  font-size: 12px;
}
</style>
