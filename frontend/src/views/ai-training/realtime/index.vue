<template>
  <div class="realtime-training-container">
    <el-row :gutter="20">
      <el-col :span="16">
        <el-card class="video-card">
          <template #header>
            <div class="card-header">
              <span>实时训练监控</span>
              <div class="header-actions">
                <el-select v-model="selectedCamera" placeholder="选择摄像头" style="width: 180px" @change="handleCameraChange">
                  <el-option label="前置摄像头" value="front" />
                  <el-option label="后置摄像头" value="back" />
                  <el-option label="外接摄像头 1" value="external1" />
                </el-select>
                <el-button type="primary" size="small" @click="handleToggleCamera" :loading="cameraLoading">
                  <el-icon><VideoCamera /></el-icon>
                  {{ isCameraActive ? '关闭' : '开启' }}
                </el-button>
              </div>
            </div>
          </template>

          <div class="video-container">
            <div v-if="!isCameraActive" class="video-placeholder">
              <el-icon :size="80" color="#909399"><VideoCamera /></el-icon>
              <p>点击"开启"按钮启动摄像头</p>
              <p class="tip">AI 将实时分析您的训练姿态并提供语音指导</p>
            </div>
            <div v-else class="video-wrapper">
              <video ref="videoRef" class="video-player" autoplay playsinline muted />
              <canvas ref="canvasRef" class="pose-overlay" />
              <div class="status-overlay">
                <el-tag :type="analysisStatus === 'analyzing' ? 'success' : 'info'" size="large">
                  <el-icon class="status-icon">
                    <component :is="analysisStatus === 'analyzing' ? 'Loading' : 'Warning'" />
                  </el-icon>
                  {{ getAnalysisStatusText() }}
                </el-tag>
              </div>
            </div>
          </div>

          <div class="video-controls">
            <el-row :gutter="10">
              <el-col :span="6">
                <el-form-item label="动作选择">
                  <el-select v-model="selectedExercise" placeholder="选择训练动作" style="width: 100%">
                    <el-option v-for="ex in exercises" :key="ex.id" :label="ex.name" :value="ex.id" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="4">
                <el-form-item label="目标组数">
                  <el-input-number v-model="targetSets" :min="1" :max="20" style="width: 100%" />
                </el-form-item>
              </el-col>
              <el-col :span="4">
                <el-form-item label="每组次数">
                  <el-input-number v-model="targetReps" :min="1" :max="100" style="width: 100%" />
                </el-form-item>
              </el-col>
              <el-col :span="6">
                <el-form-item label="训练控制">
                  <el-button-group>
                    <el-button type="success" @click="handleStartTraining" :disabled="isTraining || !selectedExercise">
                      <el-icon><VideoPlay /></el-icon>
                      开始
                    </el-button>
                    <el-button type="warning" @click="handlePauseTraining" :disabled="!isTraining || isPaused">
                      <el-icon><VideoPause /></el-icon>
                      暂停
                    </el-button>
                    <el-button type="danger" @click="handleStopTraining" :disabled="!isTraining">
                      <el-icon><VideoStop /></el-icon>
                      停止
                    </el-button>
                  </el-button-group>
                </el-form-item>
              </el-col>
              <el-col :span="4">
                <el-form-item label="音量">
                  <el-slider v-model="voiceVolume" :min="0" :max="100" show-input :show-input-controls="false" />
                </el-form-item>
              </el-col>
            </el-row>
          </div>
        </el-card>
      </el-col>

      <el-col :span="8">
        <el-row :gutter="0">
          <el-col :span="24">
            <el-card class="stats-card">
              <el-row :gutter="20">
                <el-col :span="8">
                  <div class="stat-item">
                    <div class="stat-value">{{ currentSet }}</div>
                    <div class="stat-label">当前组</div>
                  </div>
                </el-col>
                <el-col :span="8">
                  <div class="stat-item">
                    <div class="stat-value">{{ currentRep }}</div>
                    <div class="stat-label">当前次</div>
                  </div>
                </el-col>
                <el-col :span="8">
                  <div class="stat-item">
                    <div class="stat-value">{{ formatTime(trainingTime) }}</div>
                    <div class="stat-label">训练时长</div>
                  </div>
                </el-col>
              </el-row>
            </el-card>
          </el-col>

          <el-col :span="24">
            <el-card class="score-card">
              <template #header>
                <span>实时评分</span>
              </template>
              <div class="score-display">
                <el-progress
                  type="dashboard"
                  :percentage="currentScore"
                  :width="150"
                  :stroke-width="12"
                  :color="getScoreColor()"
                >
                  <template #default="{ percentage }">
                    <span class="score-text">{{ percentage }}</span>
                    <span class="score-unit">分</span>
                  </template>
                </el-progress>
              </div>
              <div class="score-detail">
                <div class="score-item">
                  <span class="label">姿态准确度</span>
                  <span class="value">{{ postureAccuracy }}%</span>
                </div>
                <div class="score-item">
                  <span class="label">动作节奏</span>
                  <span class="value">{{ rhythmScore }}%</span>
                </div>
                <div class="score-item">
                  <span class="label">稳定性</span>
                  <span class="value">{{ stabilityScore }}%</span>
                </div>
              </div>
            </el-card>
          </el-col>

          <el-col :span="24">
            <el-card class="feedback-card">
              <template #header>
                <div class="feedback-header">
                  <span>实时反馈</span>
                  <el-tag :type="lastFeedbackType" size="small" v-if="lastFeedback">
                    {{ getFeedbackName(lastFeedbackType) }}
                  </el-tag>
                </div>
              </template>
              <div class="feedback-content">
                <div v-if="lastFeedback" class="current-feedback">
                  <el-icon :size="24" :color="getFeedbackIconColor()">
                    <component :is="getFeedbackIcon()" />
                  </el-icon>
                  <span class="feedback-text">{{ lastFeedback }}</span>
                </div>
                <el-empty v-else description="等待反馈..." :image-size="40" />
              </div>
              <div class="feedback-history">
                <div class="history-header">
                  <span>历史反馈</span>
                </div>
                <div class="history-list" v-if="feedbackHistory.length > 0">
                  <div v-for="(item, index) in feedbackHistory.slice(-5).reverse()" :key="index" class="history-item">
                    <el-tag :type="getFeedbackType(item.type)" size="small">
                      {{ getFeedbackName(item.type) }}
                    </el-tag>
                    <span class="history-text">{{ item.message }}</span>
                    <span class="history-time">{{ formatTime(item.timestamp) }}</span>
                  </div>
                </div>
                <el-empty v-else description="暂无历史反馈" :image-size="30" />
              </div>
            </el-card>
          </el-col>
        </el-row>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted, computed } from 'vue'
import { ElMessage } from 'element-plus'

const videoRef = ref<HTMLVideoElement | null>(null)
const canvasRef = ref<HTMLCanvasElement | null>(null)

const isCameraActive = ref(false)
const cameraLoading = ref(false)
const selectedCamera = ref('front')
const analysisStatus = ref('idle')

const isTraining = ref(false)
const isPaused = ref(false)
const selectedExercise = ref<number | null>(null)
const targetSets = ref(3)
const targetReps = ref(12)
const voiceVolume = ref(80)

const currentSet = ref(0)
const currentRep = ref(0)
const trainingTime = ref(0)
const trainingTimer = ref<number | null>(null)

const currentScore = ref(0)
const postureAccuracy = ref(0)
const rhythmScore = ref(0)
const stabilityScore = ref(0)

const lastFeedback = ref('')
const lastFeedbackType = ref('positive')
const feedbackHistory = ref<{ type: string; message: string; timestamp: string }[]>([])

interface Exercise {
  id: number
  name: string
}

const exercises = ref<Exercise[]>([
  { id: 1, name: '深蹲' },
  { id: 2, name: '俯卧撑' },
  { id: 3, name: '平板支撑' },
  { id: 4, name: '硬拉' },
  { id: 5, name: '卧推' }
])

const mockFeedbacks = [
  { type: 'positive', message: '做得很好，继续保持这个节奏！' },
  { type: 'corrective', message: '膝盖不要超过脚尖，请调整姿势' },
  { type: 'corrective', message: '背部挺直，不要弯腰' },
  { type: 'warning', message: '注意呼吸，保持均匀呼吸' },
  { type: 'encouragement', message: '加油！还有最后一组！' },
  { type: 'corrective', message: '下蹲更深一些，大腿与地面平行' },
  { type: 'positive', message: '动作标准度很高！' }
]

let analysisInterval: number | null = null

function getAnalysisStatusText(): string {
  const map: Record<string, string> = {
    idle: '等待开始',
    initializing: '初始化中...',
    analyzing: '分析中',
    paused: '已暂停',
    error: '分析错误'
  }
  return map[analysisStatus.value] || analysisStatus.value
}

function getScoreColor() {
  if (currentScore.value >= 80) return '#67C23A'
  if (currentScore.value >= 60) return '#E6A23C'
  return '#F56C6C'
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

function getFeedbackIcon() {
  const map: Record<string, string> = {
    positive: 'CircleCheck',
    corrective: 'WarningFilled',
    warning: 'Warning',
    encouragement: 'ChatDotRound'
  }
  return map[lastFeedbackType.value] || 'InfoFilled'
}

function getFeedbackIconColor() {
  const map: Record<string, string> = {
    positive: '#67C23A',
    corrective: '#E6A23C',
    warning: '#F56C6C',
    encouragement: '#409EFF'
  }
  return map[lastFeedbackType.value] || '#909399'
}

function formatTime(seconds: number): string {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
}

async function handleToggleCamera() {
  if (isCameraActive.value) {
    stopCamera()
  } else {
    await startCamera()
  }
}

async function startCamera() {
  cameraLoading.value = true
  try {
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
      const constraints: MediaStreamConstraints = {
        video: {
          facingMode: selectedCamera.value === 'front' ? 'user' : 'environment'
        },
        audio: false
      }
      
      const stream = await navigator.mediaDevices.getUserMedia(constraints)
      if (videoRef.value) {
        videoRef.value.srcObject = stream
      }
      
      isCameraActive.value = true
      analysisStatus.value = 'initializing'
      
      setTimeout(() => {
        analysisStatus.value = 'analyzing'
      }, 1000)
      
      ElMessage.success('摄像头已开启')
    } else {
      ElMessage.warning('您的浏览器不支持摄像头访问，将使用模拟数据')
      isCameraActive.value = true
      analysisStatus.value = 'analyzing'
    }
  } catch (error) {
    console.error('Camera error:', error)
    ElMessage.warning('无法访问摄像头，将使用模拟数据')
    isCameraActive.value = true
    analysisStatus.value = 'analyzing'
  } finally {
    cameraLoading.value = false
  }
}

function stopCamera() {
  if (videoRef.value && videoRef.value.srcObject) {
    const stream = videoRef.value.srcObject as MediaStream
    stream.getTracks().forEach(track => track.stop())
    videoRef.value.srcObject = null
  }
  
  isCameraActive.value = false
  analysisStatus.value = 'idle'
  ElMessage.success('摄像头已关闭')
}

function handleCameraChange() {
  if (isCameraActive.value) {
    stopCamera()
    setTimeout(startCamera, 500)
  }
}

function handleStartTraining() {
  if (!selectedExercise.value) {
    ElMessage.warning('请先选择训练动作')
    return
  }
  
  isTraining.value = true
  isPaused.value = false
  currentSet.value = 1
  currentRep.value = 0
  trainingTime.value = 0
  currentScore.value = 85
  postureAccuracy.value = 88
  rhythmScore.value = 82
  stabilityScore.value = 85
  
  trainingTimer.value = window.setInterval(() => {
    trainingTime.value++
    
    if (Math.random() > 0.7) {
      currentRep.value++
      if (currentRep.value > targetReps.value) {
        currentRep.value = 1
        currentSet.value++
        if (currentSet.value > targetSets.value) {
          handleStopTraining()
          ElMessage.success('训练完成！')
          return
        }
      }
    }
    
    currentScore.value = Math.max(60, Math.min(100, currentScore.value + Math.floor(Math.random() * 5) - 2))
    postureAccuracy.value = Math.max(60, Math.min(100, postureAccuracy.value + Math.floor(Math.random() * 5) - 2))
    rhythmScore.value = Math.max(60, Math.min(100, rhythmScore.value + Math.floor(Math.random() * 5) - 2))
    stabilityScore.value = Math.max(60, Math.min(100, stabilityScore.value + Math.floor(Math.random() * 5) - 2))
  }, 1000)
  
  analysisInterval = window.setInterval(() => {
    if (Math.random() > 0.6) {
      const feedback = mockFeedbacks[Math.floor(Math.random() * mockFeedbacks.length)]
      lastFeedback.value = feedback.message
      lastFeedbackType.value = feedback.type
      
      feedbackHistory.value.push({
        type: feedback.type,
        message: feedback.message,
        timestamp: new Date().toTimeString().substring(0, 8)
      })
      
      speakFeedback(feedback.message)
    }
  }, 4000)
  
  ElMessage.success('训练开始')
}

function handlePauseTraining() {
  isPaused.value = true
  if (trainingTimer.value) {
    clearInterval(trainingTimer.value)
    trainingTimer.value = null
  }
  if (analysisInterval) {
    clearInterval(analysisInterval)
    analysisInterval = null
  }
  analysisStatus.value = 'paused'
  ElMessage.info('训练已暂停')
}

function handleStopTraining() {
  isTraining.value = false
  isPaused.value = false
  if (trainingTimer.value) {
    clearInterval(trainingTimer.value)
    trainingTimer.value = null
  }
  if (analysisInterval) {
    clearInterval(analysisInterval)
    analysisInterval = null
  }
  analysisStatus.value = 'analyzing'
  ElMessage.info('训练已停止')
}

function speakFeedback(message: string) {
  if ('speechSynthesis' in window) {
    const utterance = new SpeechSynthesisUtterance(message)
    utterance.lang = 'zh-CN'
    utterance.volume = voiceVolume.value / 100
    utterance.rate = 1
    utterance.pitch = 1
    
    speechSynthesis.speak(utterance)
  }
}

function handleCameraChangeCallback() {
  if (isCameraActive.value) {
    stopCamera()
    setTimeout(startCamera, 500)
  }
}

onMounted(() => {
})

onUnmounted(() => {
  if (trainingTimer.value) {
    clearInterval(trainingTimer.value)
  }
  if (analysisInterval) {
    clearInterval(analysisInterval)
  }
  stopCamera()
})
</script>

<style scoped>
.realtime-training-container {
  height: 100%;
}

.video-card {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.video-container {
  flex: 1;
  min-height: 400px;
  background-color: #1a1a2e;
  border-radius: 8px;
  position: relative;
  overflow: hidden;
}

.video-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #909399;
}

.video-placeholder p {
  margin: 10px 0 0 0;
  font-size: 16px;
}

.video-placeholder .tip {
  font-size: 13px;
  color: #606266;
}

.video-wrapper {
  position: relative;
  width: 100%;
  height: 100%;
}

.video-player {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transform: scaleX(-1);
}

.pose-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.status-overlay {
  position: absolute;
  top: 20px;
  right: 20px;
}

.status-icon {
  margin-right: 5px;
}

.video-controls {
  margin-top: 20px;
  padding: 20px;
  background-color: #f5f7fa;
  border-radius: 8px;
}

.video-controls :deep(.el-form-item) {
  margin-bottom: 0;
}

.stats-card,
.score-card,
.feedback-card {
  margin-bottom: 20px;
}

.stat-item {
  text-align: center;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #409EFF;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-top: 5px;
}

.score-display {
  display: flex;
  justify-content: center;
  margin: 20px 0;
}

.score-text {
  font-size: 36px;
  font-weight: bold;
  color: #303133;
}

.score-unit {
  font-size: 14px;
  color: #909399;
}

.score-detail {
  margin-top: 20px;
}

.score-item {
  display: flex;
  justify-content: space-between;
  margin-bottom: 10px;
  font-size: 13px;
}

.score-item .label {
  color: #606266;
}

.score-item .value {
  font-weight: 500;
}

.feedback-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.feedback-content {
  min-height: 80px;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: #f5f7fa;
  border-radius: 8px;
  margin-bottom: 15px;
}

.current-feedback {
  display: flex;
  align-items: center;
  gap: 15px;
  padding: 15px;
}

.feedback-text {
  font-size: 15px;
  color: #303133;
}

.feedback-history {
  border-top: 1px solid #e4e7ed;
  padding-top: 15px;
}

.history-header {
  font-size: 13px;
  color: #909399;
  margin-bottom: 10px;
}

.history-list {
  max-height: 200px;
  overflow-y: auto;
}

.history-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 0;
  border-bottom: 1px solid #f0f2f5;
}

.history-text {
  flex: 1;
  font-size: 13px;
  color: #606266;
}

.history-time {
  font-size: 12px;
  color: #c0c4cc;
}
</style>
