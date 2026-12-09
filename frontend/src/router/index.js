import { createRouter, createWebHistory } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { defaultHomeByUser, isMobileDevice } from "../utils/format";

const LoginView = () => import("../views/LoginView.vue");
const PcLayout = () => import("../layouts/PcLayout.vue");
const DashboardView = () => import("../views/pc/DashboardView.vue");
const TasksView = () => import("../views/pc/TasksView.vue");
const SignupView = () => import("../views/pc/SignupView.vue");
const AuditView = () => import("../views/pc/AuditView.vue");
const TaskWorkspaceView = () => import("../views/pc/TaskWorkspaceView.vue");
const WorkloadsView = () => import("../views/pc/WorkloadsView.vue");
const SettingsView = () => import("../views/pc/SettingsView.vue");
const StudentCenterView = () => import("../views/pc/StudentCenterView.vue");

const MobileLayout = () => import("../views/mobile/MobileLayout.vue");
const MobileTasksView = () => import("../views/mobile/MobileTasksView.vue");
const MobileMySignupsView = () => import("../views/mobile/MobileMySignupsView.vue");

const routes = [
  { path: "/login", name: "Login", component: LoginView, meta: { public: true } },
  {
    path: "/",
    component: PcLayout,
    children: [
      { path: "", name: "RootRedirect", redirect: () => (isMobileDevice() ? "/m/tasks" : "/dashboard") },
      { path: "dashboard", name: "Dashboard", component: DashboardView, meta: { roles: ["admin", "teacher"] } },
      { path: "tasks", name: "Tasks", component: TasksView, meta: { roles: ["admin", "teacher"] } },
      { path: "signups", name: "Signup", component: SignupView, meta: { roles: ["teacher"] } },
      { path: "audit", name: "Audit", component: AuditView, meta: { roles: ["admin"] } },
      { path: "tasks/:id", name: "TaskWorkspace", component: TaskWorkspaceView, meta: { roles: ["admin", "teacher"] } },
      { path: "workloads", name: "Workloads", component: WorkloadsView, meta: { roles: ["admin", "teacher"] } },
      { path: "settings", name: "Settings", component: SettingsView, meta: { roles: ["admin"] } },
      { path: "student", name: "StudentCenter", component: StudentCenterView, meta: { roles: ["student"] } },
    ],
  },
  {
    path: "/m",
    component: MobileLayout,
    meta: { roles: ["teacher", "admin"] },
    children: [
      { path: "", redirect: "/m/tasks" },
      { path: "tasks", name: "MobileTasks", component: MobileTasksView, meta: { roles: ["teacher", "admin"] } },
      { path: "my-signups", name: "MobileMySignups", component: MobileMySignupsView, meta: { roles: ["teacher", "admin"] } },
    ],
  },
  { path: "/:pathMatch(.*)*", redirect: "/" },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

router.beforeEach((to) => {
  const auth = useAuthStore();
  if (to.meta.public) {
    if (to.path === "/login" && auth.isAuthenticated) {
      return defaultHomeByUser(auth.user);
    }
    return true;
  }

  if (!auth.isAuthenticated) {
    return { path: "/login", query: { redirect: to.fullPath } };
  }

  const allowedRoles = to.meta.roles;
  if (Array.isArray(allowedRoles) && !allowedRoles.includes(auth.user.role)) {
    return defaultHomeByUser(auth.user);
  }
  return true;
});

export default router;
