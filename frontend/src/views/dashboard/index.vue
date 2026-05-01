<template>
  <div class="dashboard-container">
    <el-row :gutter="20">
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background: #409EFF">
              <el-icon :size="24"><User /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ stats.totalUsers }}</div>
              <div class="stat-label">总用户数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background: #67C23A">
              <el-icon :size="24"><UserFilled /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ stats.activeUsers }}</div>
              <div class="stat-label">活跃用户</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background: #E6A23C">
              <el-icon :size="24"><VideoCamera /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ stats.todaySessions }}</div>
              <div class="stat-label">今日训练</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background: #F56C6C">
              <el-icon :size="24"><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ stats.alerts }}</div>
              <div class="stat-label">待处理预警</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="mt-4">
      <el-col :span="12">
        <el-card>
          <template #header>
            <span>快捷操作</span>
          </template>
          <el-row :gutter="20">
            <el-col :span="8">
              <div class="quick-action" @click="$router.push('/system/role-permissions')">
                <el-icon :size="40" color="#409EFF"><Key /></el-icon>
                <span>权限配置</span>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="quick-action" @click="$router.push('/ai-training/realtime')">
                <el-icon :size="40" color="#67C23A"><VideoPlay /></el-icon>
                <span>实时训练</span>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="quick-action" @click="$router.push('/system/users')">
                <el-icon :size="40" color="#E6A23C"><User /></el-icon>
                <span>用户管理</span>
              </div>
            </el-col>
          </el-row>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>
            <span>系统信息</span>
          </template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="当前用户">
              {{ userStore.userInfo?.full_name || userStore.userInfo?.username }}
            </el-descriptions-item>
            <el-descriptions-item label="用户角色">
              <el-tag v-for="role in userStore.roles" :key="role.id" size="small" class="mr-1">
                {{ role.name }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="是否超级管理员">
              <el-tag :type="userStore.isSuperAdmin ? 'success' : 'info'">
                {{ userStore.isSuperAdmin ? '是' : '否' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="权限数量">
              {{ userStore.permissions.length }} 个
            </el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="mt-4">
      <el-col :span="24">
        <el-card>
          <template #header>
            <span>功能模块介绍</span>
          </template>
          <el-alert
            title="AI动作纠正系统"
            type="info"
            :closable="false"
            class="mb-4"
          >
            <template #default>
              通过摄像头实时捕捉会员训练姿态，利用计算机视觉算法分析动作标准度，并提供语音指导纠正，降低运动损伤风险。
            </template>
          </el-alert>
          <el-alert
            title="角色权限配置"
            type="success"
            :closable="false"
          >
            <template #default>
              超级管理员可在网页后台勾选配置角色权限，无需修改代码即可完成权限调整，降低维护成本，提高系统灵活性。
            </template>
          </el-alert>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useUserStore } from '@/store/user'

const userStore = useUserStore()

const stats = reactive({
  totalUsers: 0,
  activeUsers: 0,
  todaySessions: 0,
  alerts: 0
})
</script>

<style scoped>
.stat-card {
  margin-bottom: 20px;
}

.stat-content {
  display: flex;
  align-items: center;
}

.stat-icon {
  width: 60px;
  height: 60px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
}

.stat-info {
  margin-left: 15px;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #333;
}

.stat-label {
  font-size: 14px;
  color: #909399;
  margin-top: 5px;
}

.quick-action {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 20px;
  cursor: pointer;
  border-radius: 8px;
  transition: all 0.3s;
}

.quick-action:hover {
  background-color: #f5f7fa;
}

.quick-action span {
  margin-top: 10px;
  color: #606266;
}

.mt-4 {
  margin-top: 20px;
}

.mb-4 {
  margin-bottom: 16px;
}

.mr-1 {
  margin-right: 4px;
}
</style>
