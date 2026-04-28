<template>
  <div class="exercises-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>动作库管理</span>
          <el-button type="primary" @click="handleCreateExercise">
            <el-icon><Plus /></el-icon>
            新建动作
          </el-button>
        </div>
      </template>

      <el-alert
        title="功能说明"
        type="info"
        :closable="false"
        class="mb-4"
      >
        <template #default>
          动作库用于定义标准训练动作，包括关键节点检测标准和纠正指导语。
          AI 动作纠正系统会根据这些标准对会员的训练姿态进行实时分析和纠正。
        </template>
      </el-alert>

      <el-row :gutter="20">
        <el-col :span="8" v-for="exercise in exercises" :key="exercise.id">
          <el-card class="exercise-card" shadow="hover">
            <template #header>
              <div class="exercise-header">
                <el-tag :type="getDifficultyType(exercise.difficulty)" size="small">
                  {{ getDifficultyName(exercise.difficulty) }}
                </el-tag>
                <el-tag size="small" type="info">{{ exercise.category }}</el-tag>
              </div>
            </template>
            <div class="exercise-content">
              <h4>{{ exercise.name }}</h4>
              <p class="exercise-code">{{ exercise.code }}</p>
              <p class="exercise-desc">{{ exercise.description || '暂无描述' }}</p>
              <div class="exercise-meta">
                <span><el-icon :size="14"><Timer /></el-icon> {{ exercise.target_duration || 30 }}秒</span>
                <span><el-icon :size="14"><VideoCamera /></el-icon> {{ exercise.keypoints?.length || 0 }}个关键点</span>
              </div>
            </div>
            <template #footer>
              <div class="exercise-footer">
                <el-button type="primary" link size="small" @click="handleEditExercise(exercise)">
                  编辑
                </el-button>
                <el-button type="warning" link size="small" @click="handleViewExercise(exercise)">
                  详情
                </el-button>
                <el-button type="danger" link size="small" @click="handleDeleteExercise(exercise)">
                  删除
                </el-button>
              </div>
            </template>
          </el-card>
        </el-col>
      </el-row>

      <el-empty v-if="exercises.length === 0" description="暂无动作定义" />
    </el-card>

    <el-dialog v-model="exerciseDialogVisible" :title="exerciseDialogTitle" width="700px">
      <el-form :model="exerciseForm" :rules="exerciseRules" ref="exerciseFormRef" label-width="100px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="动作名称" prop="name">
              <el-input v-model="exerciseForm.name" placeholder="请输入动作名称" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="动作代码" prop="code">
              <el-input v-model="exerciseForm.code" placeholder="请输入动作代码（英文）" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="分类" prop="category">
              <el-select v-model="exerciseForm.category" placeholder="请选择分类" style="width: 100%">
                <el-option label="力量训练" value="strength" />
                <el-option label="有氧运动" value="cardio" />
                <el-option label="柔韧性" value="flexibility" />
                <el-option label="核心训练" value="core" />
                <el-option label="复合动作" value="compound" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="难度" prop="difficulty">
              <el-select v-model="exerciseForm.difficulty" placeholder="请选择难度" style="width: 100%">
                <el-option label="初级" value="beginner" />
                <el-option label="中级" value="intermediate" />
                <el-option label="高级" value="advanced" />
                <el-option label="专业" value="professional" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="描述" prop="description">
          <el-input v-model="exerciseForm.description" type="textarea" :rows="2" placeholder="请输入动作描述" />
        </el-form-item>
        <el-row :gutter="20">
          <el-col :span="8">
            <el-form-item label="目标时长(秒)">
              <el-input-number v-model="exerciseForm.target_duration" :min="1" :max="3600" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="目标组数">
              <el-input-number v-model="exerciseForm.target_sets" :min="1" :max="50" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="目标次数/组">
              <el-input-number v-model="exerciseForm.target_reps" :min="1" :max="500" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-divider content-position="left">关键点检测标准</el-divider>
        <el-alert
          title="关键点说明"
          type="info"
          :closable="false"
          size="small"
          class="mb-2"
        >
          配置需要检测的身体关键点及标准角度范围，AI 将实时对比会员姿态与标准姿态的差异。
        </el-alert>
        <div class="keypoints-section">
          <div v-for="(kp, index) in exerciseForm.keypoints" :key="index" class="keypoint-item">
            <el-select v-model="kp.keypoint_name" placeholder="关键点" style="width: 140px">
              <el-option label="鼻子" value="nose" />
              <el-option label="左肩" value="left_shoulder" />
              <el-option label="右肩" value="right_shoulder" />
              <el-option label="左肘" value="left_elbow" />
              <el-option label="右肘" value="right_elbow" />
              <el-option label="左腕" value="left_wrist" />
              <el-option label="右腕" value="right_wrist" />
              <el-option label="左髋" value="left_hip" />
              <el-option label="右髋" value="right_hip" />
              <el-option label="左膝" value="left_knee" />
              <el-option label="右膝" value="right_knee" />
              <el-option label="左踝" value="left_ankle" />
              <el-option label="右踝" value="right_ankle" />
            </el-select>
            <span class="angle-label">角度:</span>
            <el-input-number v-model="kp.min_angle" :min="0" :max="180" :controls="false" placeholder="最小" style="width: 70px" />
            <span class="angle-separator">~</span>
            <el-input-number v-model="kp.max_angle" :min="0" :max="180" :controls="false" placeholder="最大" style="width: 70px" />
            <span class="tolerance-label">误差±</span>
            <el-input-number v-model="kp.tolerance" :min="0" :max="30" :controls="false" placeholder="度" style="width: 60px" />
            <el-button type="danger" link @click="removeKeypoint(index)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
          <el-button type="primary" link @click="addKeypoint">
            <el-icon><Plus /></el-icon>
            添加关键点
          </el-button>
        </div>
        <el-divider content-position="left">纠正指导语</el-divider>
        <div class="feedback-section">
          <div v-for="(fb, index) in exerciseForm.feedback_messages" :key="index" class="feedback-item">
            <el-select v-model="fb.feedback_type" placeholder="反馈类型" style="width: 100px">
              <el-option label="正面" value="positive" />
              <el-option label="纠正" value="corrective" />
              <el-option label="警告" value="warning" />
              <el-option label="鼓励" value="encouragement" />
            </el-select>
            <el-input v-model="fb.message" placeholder="语音指导语" style="width: 250px" />
            <el-input v-model="fb.trigger_condition" placeholder="触发条件" style="width: 150px" />
            <el-button type="danger" link @click="removeFeedback(index)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
          <el-button type="primary" link @click="addFeedback">
            <el-icon><Plus /></el-icon>
            添加指导语
          </el-button>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="exerciseDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveExercise" :loading="exerciseSaving">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'

interface KeypointStandard {
  keypoint_name: string
  min_angle: number
  max_angle: number
  tolerance: number
}

interface FeedbackMessage {
  feedback_type: string
  message: string
  trigger_condition: string
}

interface Exercise {
  id: number
  name: string
  code: string
  category: string
  difficulty: string
  description: string
  target_duration: number
  target_sets: number
  target_reps: number
  keypoints: KeypointStandard[]
  feedback_messages: FeedbackMessage[]
  is_active: boolean
}

const exercises = ref<Exercise[]>([
  {
    id: 1,
    name: '深蹲',
    code: 'squat',
    category: 'strength',
    difficulty: 'intermediate',
    description: '标准深蹲动作，锻炼腿部和臀部肌肉',
    target_duration: 60,
    target_sets: 4,
    target_reps: 12,
    keypoints: [
      { keypoint_name: 'left_knee', min_angle: 90, max_angle: 120, tolerance: 15 },
      { keypoint_name: 'right_knee', min_angle: 90, max_angle: 120, tolerance: 15 }
    ],
    feedback_messages: [
      { feedback_type: 'corrective', message: '膝盖不要超过脚尖', trigger_condition: 'knee_over_toe' },
      { feedback_type: 'positive', message: '做得很好，保持这个节奏', trigger_condition: 'good_form' }
    ],
    is_active: true
  },
  {
    id: 2,
    name: '俯卧撑',
    code: 'pushup',
    category: 'strength',
    difficulty: 'beginner',
    description: '标准俯卧撑动作，锻炼胸部、肩部和肱三头肌',
    target_duration: 45,
    target_sets: 3,
    target_reps: 15,
    keypoints: [
      { keypoint_name: 'left_elbow', min_angle: 90, max_angle: 120, tolerance: 10 },
      { keypoint_name: 'right_elbow', min_angle: 90, max_angle: 120, tolerance: 10 }
    ],
    feedback_messages: [
      { feedback_type: 'corrective', message: '身体保持一条直线，不要塌腰', trigger_condition: 'body_not_straight' }
    ],
    is_active: true
  },
  {
    id: 3,
    name: '平板支撑',
    code: 'plank',
    category: 'core',
    difficulty: 'intermediate',
    description: '核心力量训练动作',
    target_duration: 60,
    target_sets: 3,
    target_reps: 1,
    keypoints: [],
    feedback_messages: [],
    is_active: true
  }
])

const exerciseDialogVisible = ref(false)
const exerciseSaving = ref(false)
const isEditMode = ref(false)
const exerciseFormRef = ref<FormInstance>()

const exerciseForm = reactive({
  id: 0,
  name: '',
  code: '',
  category: 'strength',
  difficulty: 'beginner',
  description: '',
  target_duration: 60,
  target_sets: 3,
  target_reps: 12,
  keypoints: [] as KeypointStandard[],
  feedback_messages: [] as FeedbackMessage[],
  is_active: true
})

const exerciseRules: FormRules = {
  name: [{ required: true, message: '请输入动作名称', trigger: 'blur' }],
  code: [{ required: true, message: '请输入动作代码', trigger: 'blur' }]
}

const exerciseDialogTitle = computed(() => isEditMode.value ? '编辑动作' : '新建动作')

function getDifficultyName(difficulty: string): string {
  const map: Record<string, string> = {
    beginner: '初级',
    intermediate: '中级',
    advanced: '高级',
    professional: '专业'
  }
  return map[difficulty] || difficulty
}

function getDifficultyType(difficulty: string): string {
  const map: Record<string, string> = {
    beginner: 'success',
    intermediate: 'warning',
    advanced: 'danger',
    professional: ''
  }
  return map[difficulty] || 'info'
}

function handleCreateExercise() {
  isEditMode.value = false
  exerciseForm.id = 0
  exerciseForm.name = ''
  exerciseForm.code = ''
  exerciseForm.category = 'strength'
  exerciseForm.difficulty = 'beginner'
  exerciseForm.description = ''
  exerciseForm.target_duration = 60
  exerciseForm.target_sets = 3
  exerciseForm.target_reps = 12
  exerciseForm.keypoints = []
  exerciseForm.feedback_messages = []
  exerciseForm.is_active = true
  exerciseDialogVisible.value = true
}

function handleEditExercise(exercise: Exercise) {
  isEditMode.value = true
  exerciseForm.id = exercise.id
  exerciseForm.name = exercise.name
  exerciseForm.code = exercise.code
  exerciseForm.category = exercise.category
  exerciseForm.difficulty = exercise.difficulty
  exerciseForm.description = exercise.description
  exerciseForm.target_duration = exercise.target_duration
  exerciseForm.target_sets = exercise.target_sets
  exerciseForm.target_reps = exercise.target_reps
  exerciseForm.keypoints = JSON.parse(JSON.stringify(exercise.keypoints))
  exerciseForm.feedback_messages = JSON.parse(JSON.stringify(exercise.feedback_messages))
  exerciseForm.is_active = exercise.is_active
  exerciseDialogVisible.value = true
}

function handleViewExercise(exercise: Exercise) {
  ElMessage.info('详情功能开发中')
}

async function handleDeleteExercise(exercise: Exercise) {
  try {
    await ElMessageBox.confirm(`确定要删除动作 "${exercise.name}" 吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    const index = exercises.value.findIndex(e => e.id === exercise.id)
    if (index > -1) {
      exercises.value.splice(index, 1)
    }
    ElMessage.success('删除成功')
  } catch (error: any) {
    if (error !== 'cancel') {
      console.error('Failed to delete exercise:', error)
    }
  }
}

async function handleSaveExercise() {
  if (!exerciseFormRef.value) return

  await exerciseFormRef.value.validate(async (valid) => {
    if (valid) {
      exerciseSaving.value = true
      try {
        if (isEditMode.value) {
          const index = exercises.value.findIndex(e => e.id === exerciseForm.id)
          if (index > -1) {
            exercises.value[index] = { ...exercises.value[index], ...JSON.parse(JSON.stringify(exerciseForm)) }
          }
          ElMessage.success('动作更新成功')
        } else {
          const newExercise: Exercise = {
            ...JSON.parse(JSON.stringify(exerciseForm)),
            id: Date.now()
          }
          exercises.value.push(newExercise)
          ElMessage.success('动作创建成功')
        }
        exerciseDialogVisible.value = false
      } catch (error) {
        console.error('Failed to save exercise:', error)
      } finally {
        exerciseSaving.value = false
      }
    }
  })
}

function addKeypoint() {
  exerciseForm.keypoints.push({
    keypoint_name: '',
    min_angle: 90,
    max_angle: 120,
    tolerance: 10
  })
}

function removeKeypoint(index: number) {
  exerciseForm.keypoints.splice(index, 1)
}

function addFeedback() {
  exerciseForm.feedback_messages.push({
    feedback_type: 'corrective',
    message: '',
    trigger_condition: ''
  })
}

function removeFeedback(index: number) {
  exerciseForm.feedback_messages.splice(index, 1)
}
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.mb-4 {
  margin-bottom: 16px;
}

.mb-2 {
  margin-bottom: 8px;
}

.exercise-card {
  margin-bottom: 20px;
}

.exercise-header {
  display: flex;
  gap: 8px;
}

.exercise-content h4 {
  margin: 0 0 8px 0;
  font-size: 16px;
}

.exercise-code {
  font-size: 12px;
  color: #909399;
  margin: 0 0 8px 0;
}

.exercise-desc {
  font-size: 13px;
  color: #606266;
  margin: 0 0 12px 0;
  line-height: 1.5;
}

.exercise-meta {
  display: flex;
  gap: 20px;
  font-size: 13px;
  color: #909399;
}

.exercise-meta span {
  display: flex;
  align-items: center;
  gap: 4px;
}

.exercise-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.keypoints-section,
.feedback-section {
  margin-top: 12px;
}

.keypoint-item,
.feedback-item {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  padding: 12px;
  background-color: #f5f7fa;
  border-radius: 8px;
}

.angle-label,
.tolerance-label {
  font-size: 13px;
  color: #606266;
}

.angle-separator {
  color: #909399;
}
</style>
