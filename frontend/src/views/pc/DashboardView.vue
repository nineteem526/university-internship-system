<template>
  <div>
    <el-row :gutter="16" style="margin-bottom: 16px">
      <el-col :xs="12" :sm="6">
        <div class="stat-card">
          <div class="stat-label">实习任务总数</div>
          <div class="stat-val">{{ stats.total_tasks }}</div>
          <div class="stat-sub">报名中 {{ stats.status_counts?.open_signup || 0 }} / 待审核 {{ stats.status_counts?.pending_audit || 0 }}</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card">
          <div class="stat-label">进行中 / 已结课</div>
          <div class="stat-val">{{ (stats.status_counts?.in_progress || 0) + (stats.status_counts?.completed || 0) }}</div>
          <div class="stat-sub">进行中 {{ stats.status_counts?.in_progress || 0 }} · 已结课 {{ stats.status_counts?.completed || 0 }}</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card">
          <div class="stat-label">指导教师 / 参训学生</div>
          <div class="stat-val">{{ stats.teacher_count }} / {{ stats.student_count }}</div>
          <div class="stat-sub">已归档教学文档 {{ stats.doc_count }} 份</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card">
          <div class="stat-label">累计核定总工作量</div>
          <div class="stat-val">{{ stats.total_workload }}</div>
          <div class="stat-sub">已生成 {{ stats.alloc_count }} 份工作量分配表</div>
        </div>
      </el-col>
    </el-row>

    <div class="page-card">
      <div class="page-header">
        <h3 class="page-title">实习管理 8 步全流程导航</h3>
        <span class="sub-text">点击对应环节可快速进入业务模块</span>
      </div>
      <el-steps :active="8" finish-status="success" align-center>
        <el-step title="1. 发布任务" description="智能推荐关联上次任务" @click="$router.push('/tasks')" style="cursor: pointer" />
        <el-step title="2. 教师报名" description="PC / 手机端同步报名" @click="$router.push(auth.isTeacher ? '/signups' : '/tasks')" style="cursor: pointer" />
        <el-step title="3. 报名审核" description="查历史任教定负责教师" @click="$router.push(auth.isAdmin ? '/audit' : '/tasks')" style="cursor: pointer" />
        <el-step title="4. 实习文档" description="分类树与持续改进继承" @click="$router.push('/tasks')" style="cursor: pointer" />
        <el-step title="5. 参与教师" description="负责教师组建指导团队" @click="$router.push('/tasks')" style="cursor: pointer" />
        <el-step title="6. 学生考勤" description="按场次快速点名统计" @click="$router.push('/tasks')" style="cursor: pointer" />
        <el-step title="7. 成绩评定" description="考勤+实习自动算综评" @click="$router.push('/tasks')" style="cursor: pointer" />
        <el-step title="8. 工作量表" description="YAML配置算表并导出" @click="$router.push('/workloads')" style="cursor: pointer" />
      </el-steps>
    </div>

    <div class="page-card">
      <div class="page-header">
        <h3 class="page-title">近期实习任务动态</h3>
        <el-button type="primary" link @click="$router.push('/tasks')">查看全部任务 →</el-button>
      </div>
      <el-table :data="stats.recent_tasks" stripe>
        <el-table-column prop="semester" label="开设学期" width="120" />
        <el-table-column prop="course_code" label="课程编号" width="110" />
        <el-table-column prop="course_name" label="课程名称" min-width="180" />
        <el-table-column prop="class_name" label="班级" width="130" />
        <el-table-column prop="student_count" label="人数" width="80" align="center" />
        <el-table-column prop="duration_weeks" label="周数" width="80" align="center" />
        <el-table-column prop="responsible_teacher_name" label="负责教师" width="110" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="TASK_STATUS_MAP[row.status]?.type || 'info'" size="small">
              {{ TASK_STATUS_MAP[row.status]?.label || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="$router.push(`/tasks/${row.id}`)">进入工作台</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import http from "../../api/http";
import { useAuthStore } from "../../stores/auth";
import { TASK_STATUS_MAP } from "../../utils/format";

const auth = useAuthStore();
const stats = ref({
  total_tasks: 0,
  status_counts: {},
  teacher_count: 0,
  student_count: 0,
  doc_count: 0,
  alloc_count: 0,
  total_workload: 0,
  recent_tasks: [],
});

onMounted(async () => {
  stats.value = await http.get("/dashboard/stats");
});
</script>

<style scoped>
.stat-card {
  background: #ffffff;
  border-radius: 10px;
  padding: 18px 20px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.06);
}

.stat-label {
  font-size: 13px;
  color: #64748b;
  margin-bottom: 6px;
}

.stat-val {
  font-size: 26px;
  font-weight: 700;
  color: #0f172a;
  margin-bottom: 6px;
}

.stat-sub {
  font-size: 12px;
  color: #94a3b8;
}
</style>
