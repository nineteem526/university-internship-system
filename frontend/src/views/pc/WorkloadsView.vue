<template>
  <div>
    <div class="page-card" v-if="pendingTasks.length && auth.isAdmin">
      <div class="page-header" style="margin-bottom: 10px">
        <h3 class="page-title">待生成工作量分配表的进行中/已结课任务</h3>
      </div>
      <div style="display: flex; flex-wrap: wrap; gap: 10px">
        <el-tag
          v-for="pt in pendingTasks"
          :key="pt.id"
          style="cursor: pointer; padding: 8px 12px; height: auto"
          type="warning"
          @click="$router.push(`/tasks/${pt.id}`)"
        >
          {{ pt.semester }} {{ pt.course_name }}（{{ pt.responsible_teacher_name }}） → 去生成
        </el-tag>
      </div>
    </div>

    <div class="page-card">
      <div class="page-header">
        <div>
          <h3 class="page-title">教学工作量分配总表（严格对齐任务书 24 列样式）</h3>
          <span class="sub-text">所有标准班人数 N 与公式系数均实时读取自 backend/config/workload_config.yaml</span>
        </div>
        <div style="display: flex; gap: 10px; align-items: center">
          <el-select v-model="semester" placeholder="全部学期" clearable style="width: 150px" @change="loadWorkloads">
            <el-option label="2026-2027-1" value="2026-2027-1" />
            <el-option label="2025-2026-1" value="2025-2026-1" />
          </el-select>
          <el-button type="primary" @click="exportExcel">
            <el-icon style="margin-right: 4px"><Download /></el-icon>导出工作量分配表 (.xlsx)
          </el-button>
        </div>
      </div>

      <el-table :data="flatRows" :span-method="spanMethod" border stripe v-loading="loading" style="width: 100%" size="small">
        <el-table-column prop="course_code" label="课程代码" width="88" align="center" fixed="left" />
        <el-table-column prop="course_name" label="课程名称" min-width="145" align="center" fixed="left" />
        <el-table-column prop="course_nature" label="课程性质" width="95" align="center" />
        <el-table-column prop="class_name" label="合班信息" width="115" align="center" />
        <el-table-column prop="credits" label="学分" width="55" align="center" />
        <el-table-column prop="duration_weeks" label="总学时" width="65" align="center" />
        <el-table-column prop="lecture_hours" label="讲课学时" width="75" align="center" />
        <el-table-column prop="student_count" label="已选人数" width="75" align="center" />
        <el-table-column prop="r_coef" label="人数系数" width="75" align="center" />
        <el-table-column prop="c_coef" label="课程系数" width="75" align="center" />
        <el-table-column prop="teacher_names" label="教师姓名" width="130" align="center" />
        <el-table-column prop="theory_wl" label="理论工作量" width="85" align="center" />
        <el-table-column prop="batch" label="批次" width="55" align="center" />
        <el-table-column prop="batch_hours" label="学时数(周数)" width="90" align="center" />
        <el-table-column prop="ri" label="第i批实际实验人数Ri" width="110" align="center" />
        <el-table-column prop="k1" label="1+系数k1" width="75" align="center" />
        <el-table-column prop="k2" label="人数系数k2" width="80" align="center" />
        <el-table-column prop="k3" label="实验类型系数k3" width="95" align="center" />
        <el-table-column prop="k4" label="指导程度系数k4" width="95" align="center" />
        <el-table-column prop="batch_wl" label="每批工作量" width="85" align="center" />
        <el-table-column label="实践工作总量" width="105" align="center">
          <template #default="{ row }">
            <strong style="color: #1d4ed8">{{ row.total_workload.toFixed(2) }}</strong>
          </template>
        </el-table-column>
        <el-table-column label="实践指导教师个人工作量" align="center">
          <el-table-column prop="item_teacher_name" label="姓名" width="95" align="center" />
          <el-table-column label="个人工作量" width="95" align="center">
            <template #default="{ row }">
              <strong>{{ Number(row.item_personal_workload).toFixed(2) }}</strong>
            </template>
          </el-table-column>
        </el-table-column>
        <el-table-column label="备注" min-width="210">
          <template #default="{ row }">
            <div style="font-size: 12px">{{ row.remark || row.formula_desc }}</div>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import http, { downloadFile } from "../../api/http";
import { useAuthStore } from "../../stores/auth";

const auth = useAuthStore();
const loading = ref(false);
const semester = ref("2026-2027-1");
const flatRows = ref([]);
const pendingTasks = ref([]);

async function loadWorkloads() {
  loading.value = true;
  try {
    const params = semester.value ? { semester: semester.value } : {};
    const res = await http.get("/workloads", { params });
    pendingTasks.value = res.pending_tasks || [];

    const rows = [];
    for (const alloc of res.rows || []) {
      const items = alloc.items?.length
        ? alloc.items
        : [{ teacher_name: alloc.teacher_names || "-", personal_workload: alloc.total_workload }];
      items.forEach((it, idx) => {
        rows.push({
          ...alloc,
          lecture_hours: "",
          r_coef: "",
          c_coef: "",
          theory_wl: "",
          batch: "",
          batch_hours: "",
          ri: "",
          k1: "",
          k2: "",
          k3: "",
          k4: "",
          batch_wl: "",
          item_teacher_name: it.teacher_name,
          item_personal_workload: it.personal_workload,
          _rowspan: idx === 0 ? items.length : 0,
        });
      });
    }
    flatRows.value = rows;
  } finally {
    loading.value = false;
  }
}

function spanMethod({ row, columnIndex }) {
  // Merge columns 0..20 and column 23 (remark) across teachers of the same task
  if (columnIndex <= 20 || columnIndex === 23) {
    if (row._rowspan > 0) {
      return { rowspan: row._rowspan, colspan: 1 };
    }
    return { rowspan: 0, colspan: 0 };
  }
  return { rowspan: 1, colspan: 1 };
}

async function exportExcel() {
  const qs = semester.value ? `?semester=${encodeURIComponent(semester.value)}` : "";
  await downloadFile(`/workloads/export${qs}`, `高校实习教学工作量分配表_${semester.value || "全部"}.xlsx`);
}

onMounted(loadWorkloads);
</script>
