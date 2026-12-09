<template>
  <div>
    <div class="page-card" v-if="studentData">
      <div class="page-header">
        <div>
          <h3 class="page-title">学生个人实习中心</h3>
          <span class="sub-text">
            {{ studentData.student.name }}（学号：{{ studentData.student.username }}）｜ 班级：{{ studentData.student.class_name }}
            ｜ 成绩合成公式：实习 {{ studentData.grade_weights.internship * 100 }}% + 考勤 {{ studentData.grade_weights.attendance * 100 }}%
          </span>
        </div>
        <el-button @click="loadData">刷新数据</el-button>
      </div>

      <el-empty v-if="!studentData.internships.length" description="暂未分配实习任务" />

      <div v-for="item in studentData.internships" :key="item.task_id" class="stu-task-card">
        <div class="stu-task-head">
          <div>
            <strong style="font-size: 16px">{{ item.course_name }}（{{ item.course_code }}）</strong>
            <div class="sub-text" style="margin-top: 4px">
              学期：{{ item.semester }} ｜ 第 {{ item.start_week }} 周起共 {{ item.duration_weeks }} 周 ｜ 学分：{{ item.credits }}
              ｜ 负责教师：{{ item.responsible_teacher_name }}
            </div>
          </div>
          <el-tag :type="TASK_STATUS_MAP[item.status]?.type || 'info'">
            {{ TASK_STATUS_MAP[item.status]?.label || item.status }}
          </el-tag>
        </div>

        <el-row :gutter="16" style="margin-top: 14px">
          <el-col :xs="24" :md="10">
            <div class="info-box">
              <div class="box-title">我的成绩评定</div>
              <template v-if="item.grade">
                <div class="grade-line"><span>实习表现成绩：</span><strong>{{ item.grade.internship_score }}</strong></div>
                <div class="grade-line"><span>考勤折算得分：</span><strong>{{ item.grade.attendance_score }}</strong></div>
                <div class="grade-line">
                  <span>最终综合成绩：</span>
                  <strong style="color: #1d4ed8; font-size: 18px">{{ item.grade.final_score }}</strong>
                  <el-tag :type="item.grade.grade_level === '不及格' ? 'danger' : 'success'" size="small" style="margin-left: 8px">
                    {{ item.grade.grade_level }}
                  </el-tag>
                </div>
                <div class="sub-text" style="margin-top: 8px">教师评语：{{ item.grade.comment || "暂无评语" }}</div>
              </template>
              <div v-else class="sub-text" style="padding: 16px 0">
                成绩暂未评定（当前实时考勤得分：<strong>{{ item.attendance_summary.attendance_score }}</strong> 分）
              </div>
            </div>
          </el-col>

          <el-col :xs="24" :md="14">
            <div class="info-box">
              <div class="box-title">
                <span>考勤记录明细（出勤率 {{ item.attendance_summary.attendance_rate }}%，考勤分 {{ item.attendance_summary.attendance_score }}）</span>
              </div>
              <el-table :data="item.attendance_records" size="small" border v-if="item.attendance_records.length">
                <el-table-column prop="attendance_date" label="日期" width="110" />
                <el-table-column prop="session_label" label="场次" width="80" />
                <el-table-column label="状态" width="90">
                  <template #default="{ row }">
                    <el-tag :type="row.status === 'present' ? 'success' : row.status === 'absent' ? 'danger' : 'warning'" size="small">
                      {{ row.status_label }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="remark" label="备注" />
              </el-table>
              <div v-else class="sub-text" style="padding: 16px 0">暂无点名考勤记录</div>
            </div>
          </el-col>
        </el-row>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import http from "../../api/http";
import { TASK_STATUS_MAP } from "../../utils/format";

const studentData = ref(null);

async function loadData() {
  studentData.value = await http.get("/student/my-internships");
}

onMounted(loadData);
</script>

<style scoped>
.stu-task-card {
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 16px;
  margin-bottom: 16px;
  background: #fafbfc;
}

.stu-task-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  padding-bottom: 12px;
  border-bottom: 1px solid #e2e8f0;
}

.info-box {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 14px;
  height: 100%;
}

.box-title {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 10px;
  color: #1e293b;
}

.grade-line {
  display: flex;
  align-items: center;
  margin-bottom: 6px;
  font-size: 14px;
}
</style>
