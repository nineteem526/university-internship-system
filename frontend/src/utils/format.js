export const TASK_STATUS_MAP = {
  open_signup: { label: "报名中", type: "primary" },
  pending_audit: { label: "待审核", type: "warning" },
  in_progress: { label: "进行中", type: "success" },
  completed: { label: "已结课", type: "info" },
};

export const SIGNUP_STATUS_MAP = {
  applied: { label: "待审核", type: "primary" },
  selected: { label: "已中选（负责教师）", type: "success" },
  rejected: { label: "未中选", type: "info" },
  cancelled: { label: "已取消", type: "danger" },
};

export const ROLE_LABEL_MAP = {
  admin: "教务员",
  teacher: "指导教师",
  student: "学生",
};

export const ATTENDANCE_STATUS_OPTIONS = [
  { value: "present", label: "出勤", type: "success" },
  { value: "late", label: "迟到", type: "warning" },
  { value: "early_leave", label: "早退", type: "warning" },
  { value: "leave", label: "请假", type: "info" },
  { value: "absent", label: "缺勤", type: "danger" },
];

export function formatFileSize(bytes) {
  if (!bytes && bytes !== 0) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function isMobileDevice() {
  if (typeof window === "undefined") return false;
  const ua = navigator.userAgent || "";
  return /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(ua) || window.innerWidth < 768;
}

export function defaultHomeByUser(user, preferMobile = false) {
  if (!user) return "/login";
  if (user.role === "student") return "/student";
  if (user.role === "teacher" && (preferMobile || isMobileDevice())) return "/m/tasks";
  return "/dashboard";
}
