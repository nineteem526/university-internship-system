<template>
  <div>
    <div class="page-card">
      <div class="page-header">
        <div>
          <h3 class="page-title">实习任务报名审核（教务员）</h3>
          <span class="sub-text">仅允许在报名截止日期后审核；点击每位报名教师右侧「历史实习任务任教情况」超链接可追溯往年带队表现</span>
        </div>
        <el-button @click="loadTasks">刷新待审核任务</el-button>
      </div>

      <el-row :gutter="16">
        <el-col :xs="24" :md="9">
          <div class="panel-box">
            <div class="panel-title">待审核及报名中任务</div>
            <div v-if="!auditTasks.length" class="sub-text" style="padding: 20px 0; text-align: center">
              当前暂无待审核任务
            </div>
            <div
              v-for="t in auditTasks"
              :key="t.id"
              class="task-pick-item"
              :class="{ active: selectedTask?.id === t.id }"
              @click="selectTask(t)"
            >
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px">
                <strong>{{ t.course_name }}</strong>
                <el-tag :type="TASK_STATUS_MAP[t.status]?.type || 'info'" size="small">
                  {{ TASK_STATUS_MAP[t.status]?.label }}
                </el-tag>
              </div>
              <div class="sub-text">{{ t.semester }} · {{ t.course_code }} · {{ t.class_name }}</div>
              <div class="sub-text" style="margin-top: 4px">
                截止时间：{{ t.signup_deadline }} · 已报 {{ t.signup_count }} 人
              </div>
            </div>
          </div>
        </el-col>

        <el-col :xs="24" :md="15">
          <div class="panel-box" v-if="selectedTask">
            <div class="page-header" style="margin-bottom: 12px">
              <div>
                <h4 style="margin: 0">{{ selectedTask.course_name }} — 报名教师审核名单</h4>
                <span class="sub-text">
                  {{ selectedTask.semester }} · {{ selectedTask.class_name }}（{{ selectedTask.student_count }}人，{{ selectedTask.duration_weeks }}周）
                </span>
              </div>
              <el-button
                v-if="selectedTask.status === 'open_signup' && !selectedTask.can_audit"
                type="warning"
                size="small"
                @click="closeSignupNow"
              >
                提前截止报名以立即审核
              </el-button>
            </div>

            <el-alert
              v-if="selectedTask.status === 'open_signup' && !selectedTask.can_audit"
              title="该任务尚未到达报名截止时间，需等待截止或点击右上角“提前截止报名”后才可选定负责教师。"
              type="warning"
              :closable="false"
              style="margin-bottom: 12px"
            />

            <el-table :data="signups" v-loading="loadingSignups" border stripe>
              <el-table-column prop="teacher_name" label="报名教师" width="110" />
              <el-table-column prop="title" label="职称" width="95" />
              <el-table-column prop="department" label="所属院系" min-width="140" show-overflow-tooltip />
              <el-table-column prop="note" label="报名说明" min-width="160" show-overflow-tooltip />
              <el-table-column label="历史任教情况" width="175" align="center">
                <template #default="{ row }">
                  <a class="history-link" href="javascript:void(0)" @click="openTeacherHistory(row.teacher_id)">
                    历史实习任务任教情况 ({{ row.history_task_count }})
                  </a>
                </template>
              </el-table-column>
              <el-table-column label="审核操作" width="130" align="center" fixed="right">
                <template #default="{ row }">
                  <el-button
                    type="primary"
                    size="small"
                    :disabled="!selectedTask.can_audit"
                    @click="selectResponsible(row)"
                  >
                    选定负责教师
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
          <div v-else class="panel-box" style="text-align: center; padding: 60px 20px; color: #94a3b8">
            请从左侧选择一个待审核实习任务查看报名名单
          </div>
        </el-col>
      </el-row>
    </div>

    <!-- 历史实习任务任教情况超链接抽屉 -->
    <el-drawer v-model="historyDrawer" title="教师历史实习任务任教情况" size="620px">
      <div v-if="historyData" v-loading="loadingHistory">
        <div class="history-header">
          <div>
            <h3 style="margin: 0 0 4px">{{ historyData.teacher.name }}（{{ historyData.teacher.username }}）</h3>
            <div class="sub-text">{{ historyData.teacher.department }} · {{ historyData.teacher.title }} · {{ historyData.teacher.phone }}</div>
          </div>
        </div>

        <el-row :gutter="10" style="margin: 14px 0">
          <el-col :span="6">
            <div class="mini-stat"><div class="sub-text">累计带队</div><strong>{{ historyData.stats.total_tasks }} 次</strong></div>
          </el-col>
          <el-col :span="6">
            <div class="mini-stat"><div class="sub-text">担任负责人</div><strong>{{ historyData.stats.responsible_count }} 次</strong></div>
          </el-col>
          <el-col :span="6">
            <div class="mini-stat"><div class="sub-text">指导学生数</div><strong>{{ historyData.stats.total_students }} 人</strong></div>
          </el-col>
          <el-col :span="6">
            <div class="mini-stat"><div class="sub-text">累计工作量</div><strong>{{ historyData.stats.total_workload }}</strong></div>
          </el-col>
        </el-row>

        <el-table :data="historyData.history" border stripe size="small">
          <el-table-column prop="semester" label="学期" width="105" />
          <el-table-column prop="course_name" label="课程名称" min-width="140" />
          <el-table-column prop="class_name" label="班级" width="100" />
          <el-table-column prop="role_label" label="角色" width="85" />
          <el-table-column prop="personal_workload" label="工作量" width="75" align="center" />
          <el-table-column label="学生均分" width="85" align="center">
            <template #default="{ row }">{{ row.avg_final_score ?? "-" }}</template>
          </el-table-column>
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import http from "../../api/http";
import { TASK_STATUS_MAP } from "../../utils/format";

const route = useRoute();
const router = useRouter();

const auditTasks = ref([]);
const selectedTask = ref(null);
const signups = ref([]);
const loadingSignups = ref(false);

const historyDrawer = ref(false);
const loadingHistory = ref(false);
const historyData = ref(null);

async function loadTasks() {
  const all = await http.get("/tasks");
  auditTasks.value = all.filter((t) => t.status === "pending_audit" || t.status === "open_signup");
  const qId = Number(route.query.taskId);
  if (qId) {
    const found = auditTasks.value.find((t) => t.id === qId);
    if (found) {
      await selectTask(found);
      return;
    }
  }
  if (auditTasks.value.length) {
    const target = selectedTask.value
      ? auditTasks.value.find((t) => t.id === selectedTask.value.id) || auditTasks.value[0]
      : auditTasks.value[0];
    await selectTask(target);
  } else {
    selectedTask.value = null;
    signups.value = [];
  }
}

async function selectTask(task) {
  selectedTask.value = task;
  loadingSignups.value = true;
  try {
    signups.value = await http.get(`/tasks/${task.id}/signups`);
  } finally {
    loadingSignups.value = false;
  }
}

async function closeSignupNow() {
  await http.post(`/tasks/${selectedTask.value.id}/close-signup`);
  ElMessage.success("报名已提前截止，现在可以审核选定负责教师");
  await loadTasks();
}

async function openTeacherHistory(teacherId) {
  historyDrawer.value = true;
  loadingHistory.value = true;
  try {
    historyData.value = await http.get(`/teachers/${teacherId}/history`);
  } finally {
    loadingHistory.value = false;
  }
}

async function selectResponsible(row) {
  await ElMessageBox.confirm(
    `确定选定 ${row.teacher_name} 为《${selectedTask.value.course_name}》的本次负责教师？审核后任务将进入进行中阶段。`,
    "审核确认",
    { type: "success" }
  );
  await http.post(`/tasks/${selectedTask.value.id}/audit`, { teacher_id: row.teacher_id });
  ElMessage.success(`已选定 ${row.teacher_name} 为负责教师`);
  const finishedId = selectedTask.value.id;
  await loadTasks();
  router.push(`/tasks/${finishedId}`);
}

onMounted(loadTasks);
</script>

<style scoped>
.panel-box {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 14px;
  background: #ffffff;
}

.panel-title {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 12px;
  color: #1e293b;
}

.task-pick-item {
  padding: 12px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  margin-bottom: 10px;
  cursor: pointer;
  transition: all 0.15s;
}

.task-pick-item:hover {
  border-color: #93c5fd;
}

.task-pick-item.active {
  border-color: #2563eb;
  background: #eff6ff;
}

.history-link {
  color: #2563eb;
  text-decoration: underline;
  font-weight: 500;
}

.history-header {
  padding-bottom: 10px;
  border-bottom: 1px solid #e2e8f0;
}

.mini-stat {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 8px 10px;
  text-align: center;
}
</style>
