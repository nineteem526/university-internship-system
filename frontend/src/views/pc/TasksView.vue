<template>
  <div class="page-card">
    <div class="page-header">
      <div>
        <h3 class="page-title">实习任务管理列表</h3>
        <span class="sub-text">覆盖任务发布（一年前同学期相似任务推荐）、状态流转与教学工作台入口</span>
      </div>
      <div style="display: flex; gap: 10px; align-items: center; flex-wrap: wrap">
        <el-select v-model="filters.semester" placeholder="全部学期" clearable style="width: 140px" @change="loadTasks">
          <el-option label="2026-2027-1" value="2026-2027-1" />
          <el-option label="2025-2026-1" value="2025-2026-1" />
        </el-select>
        <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 125px" @change="loadTasks">
          <el-option label="报名中" value="open_signup" />
          <el-option label="待审核" value="pending_audit" />
          <el-option label="进行中" value="in_progress" />
          <el-option label="已结课" value="completed" />
        </el-select>
        <el-input v-model="filters.keyword" placeholder="搜课程名/编号/班级" clearable style="width: 180px" @keyup.enter="loadTasks" @clear="loadTasks" />
        <el-button @click="loadTasks">查询</el-button>
        <el-button v-if="auth.isAdmin" type="primary" @click="openCreateDialog">
          <el-icon style="margin-right: 4px"><Plus /></el-icon>发布实习任务
        </el-button>
      </div>
    </div>

    <el-table :data="tasks" v-loading="loading" stripe border>
      <el-table-column prop="semester" label="开设学期" width="115" />
      <el-table-column prop="course_code" label="课程编号" width="100" />
      <el-table-column label="课程名称" min-width="180">
        <template #default="{ row }">
          <div style="font-weight: 600">{{ row.course_name }}</div>
          <div v-if="row.previous_task_summary" class="sub-text" style="font-size: 12px">
            关联上次：{{ row.previous_task_summary.semester }} {{ row.previous_task_summary.course_name }}
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="course_category" label="课程类别（表2）" min-width="145" show-overflow-tooltip />
      <el-table-column prop="class_name" label="班级" width="115" />
      <el-table-column label="人数/学分" width="95" align="center">
        <template #default="{ row }">{{ row.student_count }}人 / {{ row.credits }}</template>
      </el-table-column>
      <el-table-column label="起止周" width="95" align="center">
        <template #default="{ row }">第{{ row.start_week }}周起 {{ row.duration_weeks }}周</template>
      </el-table-column>
      <el-table-column prop="signup_deadline" label="报名截止" width="155" />
      <el-table-column label="负责教师 / 报名" width="135">
        <template #default="{ row }">
          <span v-if="row.responsible_teacher_name">{{ row.responsible_teacher_name }}</span>
          <span v-else class="sub-text">已报名 {{ row.signup_count }} 人</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="95" align="center">
        <template #default="{ row }">
          <el-tag :type="TASK_STATUS_MAP[row.status]?.type || 'info'" size="small">
            {{ TASK_STATUS_MAP[row.status]?.label || row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="245" fixed="right">
        <template #default="{ row }">
          <el-button type="primary" link @click="$router.push(`/tasks/${row.id}`)">工作台</el-button>
          <el-button
            v-if="auth.isAdmin && row.status === 'open_signup'"
            type="warning"
            link
            @click="closeSignupEarly(row)"
          >
            提前截止
          </el-button>
          <el-button
            v-if="auth.isAdmin && row.status === 'pending_audit'"
            type="success"
            link
            @click="$router.push({ path: '/audit', query: { taskId: row.id } })"
          >
            去审核
          </el-button>
          <el-button
            v-if="auth.isAdmin && row.status === 'in_progress'"
            type="success"
            link
            @click="completeTask(row)"
          >
            结课
          </el-button>
          <el-button v-if="auth.isAdmin" type="danger" link @click="deleteTask(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 发布实习任务弹窗 -->
    <el-dialog v-model="dialogVisible" title="发布实习任务" width="760px" destroy-on-close>
      <el-form :model="form" label-width="115px">
        <el-row :gutter="14">
          <el-col :span="12">
            <el-form-item label="开设学期" required>
              <el-input v-model="form.semester" placeholder="如 2026-2027-1" @blur="fetchRecommendations" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="课程编号" required>
              <el-input v-model="form.course_code" placeholder="如 5105500" @blur="fetchRecommendations" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="14">
          <el-col :span="12">
            <el-form-item label="课程名称" required>
              <el-input v-model="form.course_name" placeholder="输入名称自动推荐一年前相似任务" @input="debouncedRecommend" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="课程性质">
              <el-input v-model="form.course_nature" placeholder="实践必修课 / 实践环节" />
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 一年前同学期相似任务推荐框 -->
        <el-form-item label="关联上次任务">
          <div class="recommend-box">
            <div class="recommend-header">
              <span>检索目标学期：<strong>{{ recInfo.target_semester || "输入学期后自动计算" }}</strong></span>
              <el-button size="small" type="primary" link @click="fetchRecommendations">立即刷新推荐</el-button>
            </div>
            <el-select
              v-model="form.previous_task_id"
              placeholder="不选表示首次安排该实习任务"
              clearable
              style="width: 100%; margin-bottom: 8px"
            >
              <el-option
                v-for="cand in recInfo.candidates"
                :key="cand.id"
                :label="`[${cand.semester}] ${cand.course_code} ${cand.course_name} (相似度 ${cand.similarity_score}%)`"
                :value="cand.id"
              />
            </el-select>
            <div v-if="recInfo.candidates.length" class="rec-chips">
              <div
                v-for="cand in recInfo.candidates.slice(0, 3)"
                :key="cand.id"
                class="rec-item"
                :class="{ active: form.previous_task_id === cand.id }"
                @click="form.previous_task_id = cand.id"
              >
                <el-tag v-if="cand.is_recommended" type="success" size="small" style="margin-right: 6px">最相似推荐</el-tag>
                <span>{{ cand.course_name }}（{{ cand.class_name }}）</span>
                <span class="sub-text" style="margin-left: auto">匹配度 {{ cand.similarity_score }}%</span>
              </div>
            </div>
            <div v-else class="sub-text">一年前同学期暂无可关联任务，可保持留空（表示首次任务）</div>
          </div>
        </el-form-item>

        <el-row :gutter="14">
          <el-col :span="12">
            <el-form-item label="课程类别(表2)" required>
              <el-select v-model="form.course_category" style="width: 100%">
                <el-option v-for="cat in categoryOptions" :key="cat" :label="cat" :value="cat" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="实习环节(表1)" required>
              <el-select v-model="form.internship_type" style="width: 100%">
                <el-option v-for="tp in typeOptions" :key="tp" :label="tp" :value="tp" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="14">
          <el-col :span="8">
            <el-form-item label="学分" required>
              <el-input-number v-model="form.credits" :min="0.5" :max="20" :step="0.5" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="班级" required>
              <el-input v-model="form.class_name" placeholder="如 计算机2301班" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="学生人数" required>
              <el-input-number v-model="form.student_count" :min="1" :max="500" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="14">
          <el-col :span="8">
            <el-form-item label="起始周" required>
              <el-input-number v-model="form.start_week" :min="1" :max="25" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="实习周数" required>
              <el-input-number v-model="form.duration_weeks" :min="1" :max="20" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="报名截止日期" required>
              <el-date-picker
                v-model="form.signup_deadline"
                type="datetime"
                value-format="YYYY-MM-DDTHH:mm:ss"
                placeholder="选择截止时间"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="具体要求">
          <el-input v-model="form.requirements" type="textarea" :rows="2" placeholder="输入实习目标、提交物与考核要求" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" placeholder="可选备注信息" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitTask">确认发布</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import http from "../../api/http";
import { useAuthStore } from "../../stores/auth";
import { TASK_STATUS_MAP } from "../../utils/format";

const auth = useAuthStore();
const loading = ref(false);
const tasks = ref([]);
const filters = reactive({
  semester: "",
  status: "",
  keyword: "",
});

const dialogVisible = ref(false);
const submitting = ref(false);
const categoryOptions = ref([]);
const typeOptions = ref([]);
const recInfo = ref({ target_semester: "", candidates: [], recommended_task_id: null });

const form = reactive({
  semester: "2026-2027-1",
  course_code: "",
  course_name: "",
  course_nature: "实践必修课",
  course_category: "",
  internship_type: "",
  credits: 2.0,
  class_name: "计算机2301班",
  student_count: 40,
  start_week: 16,
  duration_weeks: 2,
  requirements: "",
  remark: "",
  signup_deadline: "",
  previous_task_id: null,
});

let recTimer = null;
function debouncedRecommend() {
  clearTimeout(recTimer);
  recTimer = setTimeout(fetchRecommendations, 300);
}

async function fetchRecommendations() {
  if (!form.semester || !form.course_name.trim()) return;
  const res = await http.get("/tasks/recommend-previous", {
    params: {
      semester: form.semester,
      course_name: form.course_name.trim(),
      course_code: form.course_code.trim(),
    },
  });
  recInfo.value = res;
  if (res.recommended_task_id && form.previous_task_id === null) {
    form.previous_task_id = res.recommended_task_id;
  }
}

async function loadConfigOptions() {
  const res = await http.get("/config/workload");
  categoryOptions.value = Object.keys(res.config.standard_class_size || {});
  typeOptions.value = Object.keys(res.config.internship_type_rules || {});
  if (!form.course_category && categoryOptions.value.length) form.course_category = categoryOptions.value[0];
  if (!form.internship_type && typeOptions.value.length) form.internship_type = typeOptions.value[2] || typeOptions.value[0];
}

async function loadTasks() {
  loading.value = true;
  try {
    const params = {};
    if (filters.semester) params.semester = filters.semester;
    if (filters.status) params.status = filters.status;
    if (filters.keyword) params.keyword = filters.keyword;
    tasks.value = await http.get("/tasks", { params });
  } finally {
    loading.value = false;
  }
}

function defaultFutureDeadline() {
  const dt = new Date(Date.now() + 7 * 24 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T23:59:59`;
}

async function openCreateDialog() {
  await loadConfigOptions();
  form.course_code = "";
  form.course_name = "";
  form.previous_task_id = null;
  form.requirements = "";
  form.remark = "";
  form.signup_deadline = defaultFutureDeadline();
  recInfo.value = { target_semester: "2025-2026-1", candidates: [], recommended_task_id: null };
  dialogVisible.value = true;
}

async function submitTask() {
  if (!form.course_code.trim() || !form.course_name.trim() || !form.signup_deadline) {
    ElMessage.warning("请填写课程编号、名称和报名截止日期");
    return;
  }
  submitting.value = true;
  try {
    await http.post("/tasks", { ...form });
    ElMessage.success("实习任务发布成功");
    dialogVisible.value = false;
    await loadTasks();
  } finally {
    submitting.value = false;
  }
}

async function closeSignupEarly(row) {
  await ElMessageBox.confirm(`确认提前截止《${row.course_name}》的教师报名并进入审核阶段？`, "提前截止报名", {
    type: "warning",
  });
  await http.post(`/tasks/${row.id}/close-signup`);
  ElMessage.success("报名已截止，任务已进入待审核状态");
  await loadTasks();
}

async function completeTask(row) {
  await ElMessageBox.confirm(`确认将《${row.course_name}》标记为已结课？`, "确认结课", { type: "info" });
  await http.post(`/tasks/${row.id}/complete`);
  ElMessage.success("任务已结课");
  await loadTasks();
}

async function deleteTask(row) {
  await ElMessageBox.confirm(`确定删除实习任务《${row.course_name}》吗？关联记录将一并清理。`, "确认删除", {
    type: "danger",
  });
  await http.delete(`/tasks/${row.id}`);
  ElMessage.success("任务已删除");
  await loadTasks();
}

onMounted(loadTasks);
</script>

<style scoped>
.recommend-box {
  width: 100%;
  padding: 12px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
}

.recommend-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  color: #475569;
  margin-bottom: 8px;
}

.rec-chips {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.rec-item {
  display: flex;
  align-items: center;
  padding: 6px 10px;
  border-radius: 6px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  cursor: pointer;
  font-size: 13px;
}

.rec-item.active {
  border-color: #2563eb;
  background: #eff6ff;
}
</style>
