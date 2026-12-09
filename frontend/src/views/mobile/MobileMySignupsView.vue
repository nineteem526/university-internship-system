<template>
  <div v-loading="loading">
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px">
      <strong style="font-size: 15px">我的报名状态 ({{ list.length }})</strong>
      <el-button size="small" @click="loadMySignups">刷新</el-button>
    </div>

    <el-empty v-if="!list.length" description="暂无报名记录" />

    <div v-for="s in list" :key="s.signup_id" class="m-card">
      <div class="m-card-head">
        <div>
          <div class="m-course">{{ s.course_name }}</div>
          <div class="m-meta">{{ s.semester }} · {{ s.course_code }} · {{ s.class_name }}</div>
        </div>
        <el-tag :type="SIGNUP_STATUS_MAP[s.signup_status]?.type || 'info'" size="small">
          {{ SIGNUP_STATUS_MAP[s.signup_status]?.label || s.signup_status }}
        </el-tag>
      </div>
      <div class="m-meta" style="margin-top: 8px">报名时间：{{ s.applied_at }}</div>
      <div class="m-meta" v-if="s.note">报名说明：{{ s.note }}</div>
      <div style="margin-top: 10px; display: flex; gap: 8px">
        <el-button
          v-if="s.signup_status === 'selected'"
          type="primary"
          size="small"
          @click="$router.push(`/tasks/${s.task_id}`)"
        >
          进入PC工作台
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import http from "../../api/http";
import { SIGNUP_STATUS_MAP } from "../../utils/format";

const loading = ref(false);
const list = ref([]);

async function loadMySignups() {
  loading.value = true;
  try {
    list.value = await http.get("/signups/my");
  } finally {
    loading.value = false;
  }
}

onMounted(loadMySignups);
</script>

<style scoped>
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
  margin-top: 4px;
}
</style>
