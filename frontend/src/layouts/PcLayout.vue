<template>
  <el-container class="pc-shell">
    <el-aside width="224px" class="pc-aside">
      <div class="aside-logo" @click="goHome">
        <el-icon :size="22"><School /></el-icon>
        <span>高校实习管理系统</span>
      </div>

      <el-menu
        :default-active="activeMenu"
        background-color="#0f172a"
        text-color="#cbd5e1"
        active-text-color="#ffffff"
        router
      >
        <template v-if="auth.isStudent">
          <el-menu-item index="/student">
            <el-icon><Reading /></el-icon>
            <span>我的实习与成绩</span>
          </el-menu-item>
        </template>

        <template v-else>
          <el-menu-item index="/dashboard">
            <el-icon><DataAnalysis /></el-icon>
            <span>系统概览</span>
          </el-menu-item>
          <el-menu-item index="/tasks">
            <el-icon><Tickets /></el-icon>
            <span>{{ auth.isAdmin ? "实习任务管理" : "实习任务与工作台" }}</span>
          </el-menu-item>
          <el-menu-item v-if="auth.isTeacher" index="/signups">
            <el-icon><EditPen /></el-icon>
            <span>任务报名（PC/手机）</span>
          </el-menu-item>
          <el-menu-item v-if="auth.isAdmin" index="/audit">
            <el-icon><Stamp /></el-icon>
            <span>报名审核选定</span>
          </el-menu-item>
          <el-menu-item index="/workloads">
            <el-icon><Grid /></el-icon>
            <span>工作量分配总表</span>
          </el-menu-item>
          <el-menu-item v-if="auth.isAdmin" index="/settings">
            <el-icon><Setting /></el-icon>
            <span>系统参数与档案配置</span>
          </el-menu-item>
        </template>
      </el-menu>
    </el-aside>

    <el-container class="pc-main-wrap">
      <el-header class="pc-header">
        <div class="header-left">
          <span class="semester-pill">当前学期：2026-2027-1</span>
        </div>

        <div class="header-right">
          <el-button v-if="auth.isTeacher || auth.isAdmin" size="small" type="primary" plain @click="openMobilePreview">
            <el-icon style="margin-right: 4px"><Cellphone /></el-icon>
            移动端 H5 报名 / 扫码
          </el-button>

          <el-tag :type="auth.isAdmin ? 'danger' : auth.isTeacher ? 'primary' : 'success'" effect="dark">
            {{ ROLE_LABEL_MAP[auth.user?.role] }}
          </el-tag>

          <el-dropdown @command="handleCommand">
            <span class="user-dropdown">
              {{ auth.user?.name }} ({{ auth.user?.username }})
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="password">修改登录密码</el-dropdown-item>
                <el-dropdown-item v-if="!auth.isStudent" command="mobile">进入移动端 H5 视图</el-dropdown-item>
                <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="pc-content">
        <router-view />
      </el-main>
    </el-container>

    <!-- 移动端二维码与预览弹窗 -->
    <el-dialog v-model="qrDialogVisible" title="移动端实习任务报名入口" width="420px">
      <div style="text-align: center">
        <p class="sub-text" style="margin-top: 0">
          教师可使用手机或平板浏览器扫描下方二维码（需处于同一局域网），或直接点击下方按钮预览移动端 H5 报名界面。
        </p>
        <img v-if="qrInfo.qr_data_url" :src="qrInfo.qr_data_url" alt="移动端报名二维码" style="width: 210px; height: 210px; border: 1px solid #e2e8f0; border-radius: 8px" />
        <div style="margin-top: 12px; font-size: 13px; color: #334155; word-break: break-all">
          局域网访问地址：<strong>{{ qrInfo.url }}</strong>
        </div>
      </div>
      <template #footer>
        <el-button @click="qrDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="goMobile">在当前窗口预览移动端 H5</el-button>
      </template>
    </el-dialog>

    <!-- 修改密码弹窗 -->
    <el-dialog v-model="pwdDialogVisible" title="修改登录密码" width="400px">
      <el-form :model="pwdForm" label-width="90px">
        <el-form-item label="原密码">
          <el-input v-model="pwdForm.old_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="pwdForm.new_password" type="password" show-password placeholder="至少4位" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitPassword">确认修改</el-button>
      </template>
    </el-dialog>
  </el-container>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import http from "../api/http";
import { useAuthStore } from "../stores/auth";
import { ROLE_LABEL_MAP, defaultHomeByUser } from "../utils/format";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const activeMenu = computed(() => {
  if (route.path.startsWith("/tasks/")) return "/tasks";
  return route.path;
});

const qrDialogVisible = ref(false);
const qrInfo = ref({ url: "", qr_data_url: "" });

const pwdDialogVisible = ref(false);
const pwdForm = reactive({ old_password: "", new_password: "" });

function goHome() {
  router.push(defaultHomeByUser(auth.user));
}

async function openMobilePreview() {
  qrDialogVisible.value = true;
  try {
    qrInfo.value = await http.get("/system/mobile-qr");
  } catch {
    // handled by interceptor
  }
}

function goMobile() {
  qrDialogVisible.value = false;
  router.push("/m/tasks");
}

function handleCommand(cmd) {
  if (cmd === "logout") {
    auth.logout();
    router.replace("/login");
  } else if (cmd === "mobile") {
    router.push("/m/tasks");
  } else if (cmd === "password") {
    pwdForm.old_password = "";
    pwdForm.new_password = "";
    pwdDialogVisible.value = true;
  }
}

async function submitPassword() {
  if (!pwdForm.old_password || !pwdForm.new_password) {
    ElMessage.warning("请填写完整密码信息");
    return;
  }
  await http.post("/auth/change-password", pwdForm);
  ElMessage.success("密码修改成功");
  pwdDialogVisible.value = false;
}
</script>

<style scoped>
.pc-shell {
  height: 100vh;
}

.pc-aside {
  background-color: #0f172a;
  display: flex;
  flex-direction: column;
}

.aside-logo {
  height: 60px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 18px;
  color: #ffffff;
  font-weight: 600;
  font-size: 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  cursor: pointer;
}

.el-menu {
  border-right: none;
}

.pc-main-wrap {
  background: #f4f6f9;
  min-width: 0;
}

.pc-header {
  height: 60px;
  background: #ffffff;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}

.semester-pill {
  font-size: 13px;
  color: #334155;
  background: #f1f5f9;
  padding: 5px 12px;
  border-radius: 6px;
  font-weight: 500;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-dropdown {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  font-size: 14px;
  color: #1e293b;
  font-weight: 500;
}

.pc-content {
  padding: 20px;
  overflow-y: auto;
}
</style>
