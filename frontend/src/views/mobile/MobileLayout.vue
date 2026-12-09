<template>
  <div class="mobile-shell">
    <header class="m-header">
      <div>
        <div class="m-title">高校实习 · 移动报名端</div>
        <div class="m-user">{{ auth.user?.name }} ({{ auth.user?.username }})</div>
      </div>
      <div style="display: flex; gap: 8px; align-items: center">
        <el-button size="small" round @click="$router.push('/dashboard')">PC端</el-button>
        <el-button size="small" type="danger" plain round @click="logout">退出</el-button>
      </div>
    </header>

    <main class="m-body">
      <router-view />
    </main>

    <nav class="m-tabbar">
      <router-link to="/m/tasks" class="m-tab" active-class="active">
        <el-icon :size="20"><Tickets /></el-icon>
        <span>可报名任务</span>
      </router-link>
      <router-link to="/m/my-signups" class="m-tab" active-class="active">
        <el-icon :size="20"><UserFilled /></el-icon>
        <span>我的报名</span>
      </router-link>
    </nav>
  </div>
</template>

<script setup>
import { useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";

const router = useRouter();
const auth = useAuthStore();

function logout() {
  auth.logout();
  router.replace("/login");
}
</script>

<style scoped>
.mobile-shell {
  min-height: 100vh;
  max-width: 540px;
  margin: 0 auto;
  background: #f1f5f9;
  display: flex;
  flex-direction: column;
  box-shadow: 0 0 24px rgba(15, 23, 42, 0.08);
}

.m-header {
  position: sticky;
  top: 0;
  z-index: 20;
  background: linear-gradient(135deg, #1e3a8a, #2563eb);
  color: #ffffff;
  padding: 14px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.m-title {
  font-size: 16px;
  font-weight: 700;
}

.m-user {
  font-size: 12px;
  opacity: 0.85;
  margin-top: 2px;
}

.m-body {
  flex: 1;
  padding: 14px 14px 80px;
}

.m-tabbar {
  position: fixed;
  bottom: 0;
  left: 50%;
  transform: translateX(-50%);
  width: 100%;
  max-width: 540px;
  height: 60px;
  background: #ffffff;
  border-top: 1px solid #e2e8f0;
  display: grid;
  grid-template-columns: 1fr 1fr;
  z-index: 30;
}

.m-tab {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  text-decoration: none;
  color: #64748b;
  font-size: 12px;
}

.m-tab.active {
  color: #2563eb;
  font-weight: 600;
}
</style>
