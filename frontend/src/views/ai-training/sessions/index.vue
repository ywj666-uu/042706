<template>
  <div class="sessions-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>训练记录</span>
          <el-button-group>
            <el-button type="primary" @click="handleStartSession">
              <el-icon><VideoPlay /></el-icon>
              开始训练
            </el-button>
            <el-button @click="handleRefresh">
              <el-icon><Refresh /></el-icon>
              刷新
            </el-button>
          </el-button-group>
        </div>
      </template>

      <el-form :inline="true" :model="searchForm" class="search-form">
        <el-form-item label="会员">
          <el-input v-model="searchForm.member_name" placeholder="会员姓名/会员号" clearable />
        </el-form-item>
        <el-form-item label="动作">
          <el-select v-model="searchForm.exercise_id" placeholder="全部动作" clearable style="width: 150px">
            <el-option v-for="ex in exercises" :key="ex.id" :label="ex.name" :value="ex.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.status" placeholder="全部状态" clearable style="width: 120px">
            <el-option label="进行中" value="in_progress" />
            <el-option label="已完成" value="completed" />
            <el-option label="已暂停" value="paused" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </el-form-item>
        <el-form-item label="日期">
          <el-date-picker
            v-model="searchForm.date_range"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon>
            搜索
          </el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="sessions" v-loading="loading" stripe>
        <el-table-column prop="session_code" label="训练编号" width="140" />
        <el-table-column label="会员" width="120">
          <template #default="{ row }">
            {{ row.member_name }}
          </template>
        </el-table-column>
        <el-table-column label="动作" width="120">
          <template #default="{ row }">
            <el-tag size="small">{{ row.exercise_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)" size="small">
              {{ getStatusName(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="评分" width="100">
          <template #default="{ row }">
            <el-rate v-model="row.score" disabled show-score text-color="#ff9900" :max="100" />
          </template>
        </el-table-column>
        <el-table-column label="纠正次数" width="100">
          <template #default="{ row }">
            <el-tag v-if="row.feedback_count > 0" type="warning" size="small">
              {{ row.feedback_count }}次
            </el-tag>
            <span v-else class="text-muted">0</span>
          </template>
        </el-table-column>
        <el-table-column label="训练时长" width="100">
          <template #default="{ row }">
            {{ formatDuration(row.actual_duration) }}
          </template>
        </el-table-column>
        <el-table-column label="开始时间" width="160">
          <template #default="{ row }">
            {{ formatTime(row.start_time) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="handleViewSession(row)">
              详情
            </el-button>
            <template v-if="row.status === 'in_progress'">
              <el-button type="warning" link size="small" @click="handleContinueSession(row)">
                继续
              </el-button>
            </template>
            <el-button type="info" link size="small" @click="handleExportSession(row)">
              导出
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
      />
    </el-card>

    <el-dialog v-model="detailVisible" title="训练详情" width="900px">
      <el-descriptions :column="3" border v-if="currentSession">
        <el-descriptions-item label="训练编号">
          {{ currentSession.session_code }}
        </el-descriptions-item>
        <el-descriptions-item label="会员">
          {{ currentSession.member_name }}
        </el-descriptions-item>
        <el-descriptions-item label="动作">
          {{ currentSession.exercise_name }}
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="getStatusType(currentSession.status)">
            {{ getStatusName(currentSession.status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="评分">
          <el-rate v-model="currentSession.score" disabled show-score :max="100" />
        </el-descriptions-item>
        <el-descriptions-item label="训练时长">
          {{ formatDuration(currentSession.actual_duration) }}
        </el-descriptions-item>
        <el-descriptions-item label="目标组数">
          {{ currentSession.target_sets }} 组
        </el-descriptions-item>
        <el-descriptions-item label="完成组数">
          {{ currentSession.completed_sets }} 组
        </el-descriptions-item>
        <el-descriptions-item label="每组次数">
          {{ currentSession.target_reps }} 次
        </el-descriptions-item>
      </el-descriptions>

      <el-divider>纠正记录</el-divider>
      <el-table :data="currentSession?.feedback_logs || []" v-if="currentSession?.feedback_logs?.length">
        <el-table-column prop="timestamp" label="时间" width="120">
          <template #default="{ row }">
            {{ formatTime(row.timestamp) }}
          </template>
        </el-table-column>
        <el-table-column prop="feedback_type" label="类型" width="100">
          <template #default="{ row }">
            <el-tag :type="getFeedbackType(row.feedback_type)" size="small">
              {{ getFeedbackName(row.feedback_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="keypoint_name" label="关键点" width="100" />
        <el-table-column prop="current_angle" label="当前角度" width="100" />
        <el-table-column prop="target_angle" label="目标角度" width="100" />
        <el-table-column prop="message" label="指导语" />
      </el-table>
      <el-empty v-else description="暂无纠正记录" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance } from 'element-plus'

const router = useRouter()

const loading = ref(false)
const detailVisible = ref(false)
const currentSession = ref<any>(null)

interface Exercise {
  id: number
  name: string
}

interface FeedbackLog {
  timestamp: string
  feedback_type: string
  keypoint_name: string
  current_angle: number
  target_angle: string
  message: string
}

interface TrainingSession {
  id: number
  session_code: string
  member_id: number
  member_name: string
  exercise_id: number
  exercise_name: string
  status: string
  score: number
  feedback_count: number
  actual_duration: number
  start_time: string
  end_time: string
  target_sets: number
  completed_sets: number
  target_reps: number
  feedback_logs: FeedbackLog[]
}

const exercises = ref<Exercise[]>([
  { id: 1, name: '深蹲' },
  { id: 2, name: '俯卧撑' },
  { id: 3, name: '平板支撑' }
])

const sessions = ref<TrainingSession[]>([
  {
    id: 1,
    session_code: 'TS20240428001',
    member_id: 1,
    member_name: '张三',
    exercise_id: 1,
    exercise_name: '深蹲',
    status: 'completed',
    score: 85,
    feedback_count: 3,
    actual_duration: 180,
    start_time: '2024-04-28 10:30:00',
    end_time: '2024-04-28 10:33:00',
    target_sets: 4,
    completed_sets: 4,
    target_reps: 12,
    feedback_logs: [
      { timestamp: '10:30:15', feedback_type: 'corrective', keypoint_name: '左膝', current_angle: 75, target_angle: '90-120', message: '膝盖弯曲角度不够，请下蹲更深一些' },
      { timestamp: '10:31:20', feedback_type: 'warning', keypoint_name: '右膝', current_angle: 130, target_angle: '90-120', message: '膝盖超过脚尖，请注意姿势' },
      { timestamp: '10:32:00', feedback_type: 'positive', keypoint_name: '', current_angle: 0, target_angle: '', message: '做得很好，继续保持' }
    ]
  },
  {
    id: 2,
    session_code: 'TS20240428002',
    member_id: 2,
    member_name: '李四',
    exercise_id: 2,
    exercise_name: '俯卧撑',
    status: 'in_progress',
    score: 0,
    feedback_count: 0,
    actual_duration: 60,
    start_time: '2024-04-28 14:00:00',
    end_time: '',
    target_sets: 3,
    completed_sets: 1,
    target_reps: 15,
    feedback_logs: []
  },
  {
    id: 3,
    session_code: 'TS20240427001',
    member_id: 1,
    member_name: '张三',
    exercise_id: 3,
    exercise_name: '平板支撑',
    status: 'completed',
    score: 92,
    feedback_count: 1,
    actual_duration: 120,
    start_time: '2024-04-27 16:20:00',
    end_time: '2024-04-27 16:22:00',
    target_sets: 3,
    completed_sets: 3,
    target_reps: 1,
    feedback_logs: [
      { timestamp: '16:21:00', feedback_type: 'corrective', keypoint_name: '髋部', current_angle: 0, target_angle: '', message: '臀部略微下沉，请保持身体成一条直线' }
    ]
  }
])

const searchForm = reactive({
  member_name: '',
  exercise_id: null as number | null,
  status: '',
  date_range: [] as string[]
})

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 3
})

function getStatusName(status: string): string {
  const map: Record<string, string> = {
    in_progress: '进行中',
    completed: '已完成',
    paused: '已暂停',
    cancelled: '已取消'
  }
  return map[status] || status
}

function getStatusType(status: string): string {
  const map: Record<string, string> = {
    in_progress: 'primary',
    completed: 'success',
    paused: 'warning',
    cancelled: 'info'
  }
  return map[status] || 'info'
}

function getFeedbackName(type: string): string {
  const map: Record<string, string> = {
    positive: '正面',
    corrective: '纠正',
    warning: '警告',
    encouragement: '鼓励'
  }
  return map[type] || type
}

function getFeedbackType(type: string): string {
  const map: Record<string, string> = {
    positive: 'success',
    corrective: 'warning',
    warning: 'danger',
    encouragement: 'primary'
  }
  return map[type] || 'info'
}

function formatDuration(seconds: number): string {
  if (!seconds) return '0秒'
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return mins > 0 ? `${mins}分${secs}秒` : `${secs}秒`
}

function formatTime(time: string): string {
  if (!time) return '-'
  return time
}

function handleSearch() {
  ElMessage.info('搜索功能开发中')
}

function handleReset() {
  searchForm.member_name = ''
  searchForm.exercise_id = null
  searchForm.status = ''
  searchForm.date_range = []
}

function handleRefresh() {
  ElMessage.success('刷新成功')
}

function handleStartSession() {
  router.push('/ai-training/realtime')
}

function handleContinueSession(session: TrainingSession) {
  router.push(`/ai-training/realtime?sessionId=${session.id}`)
}

function handleViewSession(session: TrainingSession) {
  currentSession.value = session
  detailVisible.value = true
}

function handleExportSession(session: TrainingSession) {
  ElMessage.info('导出功能开发中')
}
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

.text-muted {
  color: #909399;
}
</style>
