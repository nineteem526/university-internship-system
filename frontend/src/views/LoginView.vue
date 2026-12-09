<template>
  <div class="login-page">
    <div class="login-container">
      <div class="brand-panel">
        <div class="brand-badge">2026-2027-1 · 工程项目实习</div>
        <h1>高校实习管理系统</h1>
        <p class="brand-desc">
          面向教务员、指导教师与学生的全流程实习教学协同平台，覆盖任务发布与跨学年智能关联、PC/移动端同步报名、审核与历史任教追溯、树形文档持续改进、考勤与综合成绩评定、配置文件驱动工作量核算。
        </p>
        <div class="feature-list">
          <div class="feature-item">
            <span class="dot"></span>
            <span>一年前同学期相似任务智能推荐关联</span>
          </div>
          <div class="feature-item">
            <span class="dot"></span>
            <span>PC 端 + 手机/平板移动端 H5 同步报名</span>
          </div>
          <div class="feature-item">
            <span class="dot"></span>
            <span>分类文档树与上次关联任务文档持续改进</span>
          </div>
          <div class="feature-item">
            <span class="dot"></span>
            <span>YAML 配置驱动 24 列工作量分配表一键导出</span>
          </div>
        </div>
      </div>

      <div class="form-panel">
        <h2>账号登录</h2>
        <p class="form-tip">请输入教务工号、教师工号或学生学号登录系统</p>

        <el-form :model="form" @submit.prevent="handleLogin" label-position="top">
          <el-form-item label="账号 / 工号 / 学号">
            <el-input
              v-model="form.username"
              placeholder="例如 admin / T1001 / 20230101"
              size="large"
              prefix-icon="User"
              clearable
            />
          </el-form-item>
          <el-form-item label="登录密码">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入登录密码"
              size="large"
              prefix-icon="Lock"
              show-password
              @keyup.enter="handleLogin"
            />
          </el-form-item>
          <el-button
            type="primary"
            size="large"
            style="width: 100%; margin-top: 8px"
            :loading="loading"
            @click="handleLogin"
          >
            立即登录
          </el-button>
        </el-form>

        <div class="demo-box" v-if="demoAccounts.length">
          <div class="demo-title">
            <span>演示快捷账号（{{ passwordHint }}）</span>
          </div>
          <div class="demo-grid">
            <el-tag
              v-for="acc in demoAccounts"
              :key="acc.username"
              class="demo-chip"
              :type="acc.role === 'admin' ? 'danger' : acc.role === 'teacher' ? 'primary' : 'success'"
              effect="light"
              @click="fillDemo(acc.username)"
            >
              {{ ROLE_LABEL_MAP[acc.role] }} · {{ acc.name }} ({{ acc.username }})
            </el-tag>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import http from "../api/http";
import { useAuthStore } from "../stores/auth";
import { ROLE_LABEL_MAP, defaultHomeByUser } from "../utils/format";

const router = useRouter();
const route = useRoute();
const auth = useAuthStore();

const loading = ref(false);
const demoAccounts = ref([]);
const defaultPassword = ref("");
const passwordHint = ref("点击标签快速填入账号");
const form = reactive({
  username: "",
  password: "",
});

function fillDemo(username) {
  form.username = username;
  if (defaultPassword.value) {
    form.password = defaultPassword.value;
  } else {
    form.password = "";
  }
}

async function handleLogin() {
  if (!form.username.trim() || !form.password) {
    ElMessage.warning("请输入账号和密码");
    return;
  }
  loading.value = true;
  try {
    const user = await auth.login(form.username.trim(), form.password);
    ElMessage.success(`欢迎回来，${user.name}`);
    const redirect = route.query.redirect;
    if (typeof redirect === "string" && redirect && redirect !== "/login") {
      router.replace(redirect);
    } else {
      router.replace(defaultHomeByUser(user));
    }
  } finally {
    loading.value = false;
  }
}

onMounted(async () => {
  try {
    const res = await http.get("/auth/demo-accounts");
    demoAccounts.value = res.accounts || [];
    defaultPassword.value = res.default_password || "";
    passwordHint.value = res.password_hint || "点击标签快速填入账号";
  } catch {
    // ignore if offline
  }
});
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #1d4ed8 100%);
}

.login-container {
  width: 100%;
  max-width: 960px;
  background: #ffffff;
  border-radius: 16px;
  overflow: hidden;
  display: grid;
  grid-template-columns: 1.15fr 1fr;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.28);
}

.brand-panel {
  padding: 44px 36px;
  background: linear-gradient(160deg, #172554 0%, #1e40af 100%);
  color: #ffffff;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.brand-badge {
  display: inline-block;
  width: fit-content;
  padding: 4px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
  font-size: 12px;
  letter-spacing: 0.5px;
  margin-bottom: 16px;
}

.brand-panel h1 {
  margin: 0 0 14px;
  font-size: 28px;
  font-weight: 700;
}

.brand-desc {
  margin: 0 0 24px;
  font-size: 14px;
  line-height: 1.75;
  color: rgba(255, 255, 255, 0.86);
}

.feature-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.feature-item {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: #e2e8f0;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #60a5fa;
  flex-shrink: 0;
}

.form-panel {
  padding: 40px 36px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.form-panel h2 {
  margin: 0 0 6px;
  font-size: 22px;
  color: #0f172a;
}

.form-tip {
  margin: 0 0 22px;
  font-size: 13px;
  color: #64748b;
}

.demo-box {
  margin-top: 22px;
  padding-top: 16px;
  border-top: 1px dashed #e2e8f0;
}

.demo-title {
  font-size: 12px;
  color: #64748b;
  margin-bottom: 10px;
}

.demo-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.demo-chip {
  cursor: pointer;
  user-select: none;
}

.demo-chip:hover {
  opacity: 0.85;
}

@media (max-width: 768px) {
  .login-container {
    grid-template-columns: 1fr;
  }
  .brand-panel {
    padding: 28px 24px;
  }
  .form-panel {
    padding: 28px 24px;
  }
}
</style>
