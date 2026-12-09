<template>
  <div>
    <div class="page-card">
      <div class="page-header">
        <div>
          <h3 class="page-title">教师实习任务报名（PC 端）</h3>
          <span class="sub-text">多个教师可同时报名同一任务，截止前可随时调整；亦支持手机/平板扫码进入移动端完成报名</span>
        </div>
        <div style="display: flex; gap: 10px">
          <el-button type="primary" plain @click="$router.push('/m/tasks')">切换至移动端 H5 视图</el-button>
          <el-button @click="loadAll">刷新列表</el-button>
        </div>
      </div>

      <el-table :data="openTasks" v-loading="loading" stripe border>
        <el-table-column prop="semester" label="开设学期" width="115" />
        <el-table-column prop="course_code" label="课程编号" width="100" />
        <el-table-column prop="course_name" label="课程名称" min-width="180" />
        <el-table-column prop="class_name" label="班级" width="120" />
        <el-table-column label="人数 / 周数 / 学分" width="145" align="center">
          <template #default="{ row }">{{ row.student_count }}人 · {{ row.duration_weeks }}周 · {{ row.credits }}分</template>
        </el-table-column>
        <el-table-column prop="signup_deadline" label="报名截止时间" width="160" />
        <el-table-column prop="signup_count" label="已报教师数" width="105" align="center" />
        <el-table-column label="我的状态" width="120" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.my_signup_status" :type="SIGNUP_STATUS_MAP[row.my_signup_status]?.type || 'info'" size="small">
              {{ SIGNUP_STATUS_MAP[row.my_signup_status]?.label }}
            </el-tag>
            <span v-else class="sub-text">未报名</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.my_signup_status !== 'applied'"
              type="primary"
              size="small"
              @click="openApplyDialog(row)"
            >
              立即报名
            </el-button>
            <el-button
              v-else
              type="danger"
              size="small"
              plain
              @click="cancelApply(row)"
            >
              取消报名
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="page-card">
      <div class="page-header">
        <h3 class="page-title">我的全部报名记录</h3>
      </div>
      <el-table :data="mySignups" stripe border>
        <el-table-column prop="semester" label="学期" width="115" />
        <el-table-column prop="course_code" label="课程编号" width="100" />
        <el-table-column prop="course_name" label="课程名称" min-width="180" />
        <el-table-column prop="class_name" label="班级" width="120" />
        <el-table-column prop="note" label="报名说明" min-width="200" show-overflow-tooltip />
        <el-table-column prop="applied_at" label="报名时间" width="160" />
        <el-table-column label="报名结果" width="140">
          <template #default="{ row }">
            <el-tag :type="SIGNUP_STATUS_MAP[row.signup_status]?.type || 'info'" size="small">
              {{ SIGNUP_STATUS_MAP[row.signup_status]?.label || row.signup_status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="130">
          <template #default="{ row }">
            <el-button
              v-if="row.signup_status === 'selected'"
              type="primary"
              link
              @click="$router.push(`/tasks/${row.task_id}`)"
            >
              进入任务工作台
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="applyVisible" title="填写实习任务报名说明" width="440px">
      <p style="margin-top: 0">拟报名课程：<strong>{{ currentTask?.course_name }}</strong>（{{ currentTask?.class_name }}）</p>
      <el-input
        v-model="applyNote"
        type="textarea"
        :rows="3"
        placeholder="可填写个人教学经历、往届带队经验或协同计划（供教务员审核参考）"
      />
      <template #footer>
        <el-button @click="applyVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="confirmApply">确认提交报名</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import http from "../../api/http";
import { SIGNUP_STATUS_MAP } from "../../utils/format";

const loading = ref(false);
const openTasks = ref([]);
const mySignups = ref([]);

const applyVisible = ref(false);
const currentTask = ref(null);
const applyNote = ref("");
const submitting = ref(false);

async function loadAll() {
  loading.value = true;
  try {
    const [tasksRes, myRes] = await Promise.all([
      http.get("/tasks", { params: { status: "open_signup" } }),
      http.get("/signups/my"),
    ]);
    openTasks.value = tasksRes;
    mySignups.value = myRes;
  } finally {
    loading.value = false;
  }
}

function openApplyDialog(row) {
  currentTask.value = row;
  applyNote.value = "";
  applyVisible.value = true;
}

async function confirmApply() {
  submitting.value = true;
  try {
    await http.post(`/tasks/${currentTask.value.id}/signup`, { note: applyNote.value });
    ElMessage.success("报名成功");
    applyVisible.value = false;
    await loadAll();
  } finally {
    submitting.value = false;
  }
}

async function cancelApply(row) {
  await ElMessageBox.confirm(`确认取消报名《${row.course_name}》吗？`, "取消报名", { type: "warning" });
  await http.delete(`/tasks/${row.id}/signup`);
  ElMessage.success("已取消报名");
  await loadAll();
}

onMounted(loadAll);
</script>
