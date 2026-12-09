<template>
  <div>
    <div class="m-filter-bar">
      <el-input v-model="keyword" placeholder="搜索课程名称或编号" clearable @input="loadTasks" />
      <el-select v-model="statusFilter" style="width: 120px" @change="loadTasks">
        <el-option label="报名中" value="open_signup" />
        <el-option label="全部任务" value="" />
      </el-select>
    </div>

    <div v-loading="loading">
      <el-empty v-if="!tasks.length" description="暂无符合条件的实习任务" />

      <div v-for="t in tasks" :key="t.id" class="m-card">
        <div class="m-card-head">
          <div>
            <div class="m-course">{{ t.course_name }}</div>
            <div class="m-meta">{{ t.semester }} · {{ t.course_code }} · {{ t.class_name }}</div>
          </div>
          <el-tag :type="TASK_STATUS_MAP[t.status]?.type || 'info'" size="small">
            {{ TASK_STATUS_MAP[t.status]?.label }}
          </el-tag>
        </div>

        <div class="m-tags">
          <el-tag size="small" effect="plain">{{ t.student_count }} 人</el-tag>
          <el-tag size="small" effect="plain">第 {{ t.start_week }} 周起 {{ t.duration_weeks }} 周</el-tag>
          <el-tag size="small" effect="plain">{{ t.credits }} 学分</el-tag>
          <el-tag size="small" type="warning" effect="plain">已报 {{ t.signup_count }} 人</el-tag>
        </div>

        <p class="m-req" v-if="t.requirements">{{ t.requirements }}</p>
        <div class="m-deadline">报名截止：{{ t.signup_deadline }}</div>

        <div class="m-actions" v-if="auth.isTeacher">
          <template v-if="t.status === 'open_signup'">
            <el-button
              v-if="t.my_signup_status !== 'applied'"
              type="primary"
              style="width: 100%"
              @click="openApply(t)"
            >
              一键报名该实习任务
            </el-button>
            <el-button
              v-else
              type="danger"
              plain
              style="width: 100%"
              @click="cancelApply(t)"
            >
              已报名（点击取消报名）
            </el-button>
          </template>
          <el-tag v-else-if="t.my_signup_status" :type="SIGNUP_STATUS_MAP[t.my_signup_status]?.type || 'info'">
            {{ SIGNUP_STATUS_MAP[t.my_signup_status]?.label }}
          </el-tag>
        </div>
      </div>
    </div>

    <el-dialog v-model="applyVisible" title="手机端快速报名" width="90%" style="max-width: 420px">
      <p style="margin-top: 0">任务：<strong>{{ targetTask?.course_name }}</strong></p>
      <el-input v-model="note" type="textarea" :rows="3" placeholder="填写报名说明（可选）" />
      <template #footer>
        <el-button @click="applyVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="confirmApply">确认报名</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import http from "../../api/http";
import { useAuthStore } from "../../stores/auth";
import { SIGNUP_STATUS_MAP, TASK_STATUS_MAP } from "../../utils/format";

const auth = useAuthStore();
const loading = ref(false);
const keyword = ref("");
const statusFilter = ref("open_signup");
const tasks = ref([]);

const applyVisible = ref(false);
const targetTask = ref(null);
const note = ref("");
const submitting = ref(false);

async function loadTasks() {
  loading.value = true;
  try {
    const params = {};
    if (statusFilter.value) params.status = statusFilter.value;
    if (keyword.value.trim()) params.keyword = keyword.value.trim();
    tasks.value = await http.get("/tasks", { params });
  } finally {
    loading.value = false;
  }
}

function openApply(t) {
  targetTask.value = t;
  note.value = "";
  applyVisible.value = true;
}

async function confirmApply() {
  submitting.value = true;
  try {
    await http.post(`/tasks/${targetTask.value.id}/signup`, { note: note.value });
    ElMessage.success("报名成功");
    applyVisible.value = false;
    await loadTasks();
  } finally {
    submitting.value = false;
  }
}

async function cancelApply(t) {
  await ElMessageBox.confirm(`确认取消《${t.course_name}》的报名？`, "提示");
  await http.delete(`/tasks/${t.id}/signup`);
  ElMessage.success("已取消报名");
  await loadTasks();
}

onMounted(loadTasks);
</script>

<style scoped>
.m-filter-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.m-card {
  background: #ffffff;
  border-radius: 12px;
  padding: 14px;
  margin-bottom: 12px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.06);
}

.m-card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}

.m-course {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.m-meta {
  font-size: 12px;
  color: #64748b;
  margin-top: 3px;
}

.m-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 10px 0;
}

.m-req {
  margin: 6px 0;
  font-size: 13px;
  color: #334155;
  line-height: 1.5;
}

.m-deadline {
  font-size: 12px;
  color: #ef4444;
  margin-bottom: 10px;
}
</style>
