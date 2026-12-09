<template>
  <div class="page-card">
    <el-tabs v-model="activeTab">
      <!-- Tab 1: 配置文件编辑 -->
      <el-tab-pane label="工作量标准人数 N 与成绩权重配置 (YAML)" name="yaml">
        <div class="page-header">
          <div>
            <h3 class="page-title">系统算法参数配置文件</h3>
            <span class="sub-text">对应任务书表 1、表 2 要求：标准人数 N 存放在配置文件中 ({{ configPath }})</span>
          </div>
          <el-button type="primary" :loading="savingCfg" @click="saveConfig">保存配置到 YAML</el-button>
        </div>

        <el-row :gutter="20" v-if="cfg">
          <el-col :xs="24" :md="14">
            <h4 style="margin-top: 0">表 2：各课程类别标准班人数 N</h4>
            <el-form label-width="300px" size="small">
              <el-form-item v-for="(val, key) in cfg.standard_class_size" :key="key" :label="key">
                <el-input-number v-model="cfg.standard_class_size[key]" :min="1" :max="200" />
              </el-form-item>
            </el-form>

            <h4>成绩合成权重（总和必须等于 1.0）</h4>
            <el-form label-width="180px" size="small">
              <el-form-item label="实习成绩权重">
                <el-input-number v-model="cfg.grade_weights.internship" :min="0" :max="1" :step="0.05" :precision="2" />
              </el-form-item>
              <el-form-item label="考勤成绩权重">
                <el-input-number v-model="cfg.grade_weights.attendance" :min="0" :max="1" :step="0.05" :precision="2" />
              </el-form-item>
            </el-form>

            <h4>考勤扣分规则（基础分 {{ cfg.attendance_rules.base_score }}）</h4>
            <el-form label-width="180px" size="small" inline>
              <el-form-item label="迟到扣分">
                <el-input-number v-model="cfg.attendance_rules.deductions.late" :min="0" :max="50" />
              </el-form-item>
              <el-form-item label="早退扣分">
                <el-input-number v-model="cfg.attendance_rules.deductions.early_leave" :min="0" :max="50" />
              </el-form-item>
              <el-form-item label="请假扣分">
                <el-input-number v-model="cfg.attendance_rules.deductions.leave" :min="0" :max="50" />
              </el-form-item>
              <el-form-item label="缺勤扣分">
                <el-input-number v-model="cfg.attendance_rules.deductions.absent" :min="0" :max="100" />
              </el-form-item>
            </el-form>
          </el-col>

          <el-col :xs="24" :md="10">
            <h4 style="margin-top: 0">当前 workload_config.yaml 实时源码</h4>
            <pre class="yaml-preview">{{ rawYaml }}</pre>
          </el-col>
        </el-row>
      </el-tab-pane>

      <!-- Tab 2: 预设文档分类树管理 -->
      <el-tab-pane label="教务预设文档分类管理" name="categories">
        <div class="page-header">
          <div>
            <h3 class="page-title">全局实习文档分类树（教务员预设）</h3>
            <span class="sub-text">支持多级子分类并设定“必须/可选”属性</span>
          </div>
          <el-button type="primary" size="small" @click="openCatModal(null)">+ 新增一级分类</el-button>
        </div>

        <el-table :data="globalTree" row-key="id" border default-expand-all>
          <el-table-column prop="name" label="分类名称" min-width="200" />
          <el-table-column label="文档属性" width="120" align="center">
            <template #default="{ row }">
              <el-tag :type="row.is_required ? 'danger' : 'info'" size="small">
                {{ row.is_required ? "必须" : "可选" }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="sort_order" label="排序号" width="90" align="center" />
          <el-table-column label="操作" width="220">
            <template #default="{ row }">
              <el-button v-if="!row.parent_id" link type="primary" size="small" @click="openCatModal(row.id)">+ 子分类</el-button>
              <el-button link type="danger" size="small" @click="deleteCategory(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- Tab 3: 用户与教师/学生档案管理 -->
      <el-tab-pane label="师生账号档案管理" name="users">
        <div class="page-header">
          <div style="display: flex; gap: 10px; align-items: center">
            <h3 class="page-title">系统用户列表</h3>
            <el-select v-model="userRoleFilter" placeholder="全部角色" clearable style="width: 120px" @change="loadUsers">
              <el-option label="教务员" value="admin" />
              <el-option label="教师" value="teacher" />
              <el-option label="学生" value="student" />
            </el-select>
          </div>
          <el-button type="primary" size="small" @click="openUserModal">+ 新增用户</el-button>
        </div>

        <el-table :data="users" border stripe>
          <el-table-column prop="username" label="工号/学号" width="120" />
          <el-table-column prop="name" label="姓名" width="110" />
          <el-table-column label="角色" width="100" align="center">
            <template #default="{ row }">
              <el-tag :type="row.role === 'admin' ? 'danger' : row.role === 'teacher' ? 'primary' : 'success'" size="small">
                {{ ROLE_LABEL_MAP[row.role] }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="department" label="院系/部门" min-width="150" />
          <el-table-column prop="title" label="职称" width="110" />
          <el-table-column prop="class_name" label="班级" width="120" />
          <el-table-column prop="phone" label="联系电话" width="125" />
          <el-table-column label="操作" width="90" align="center">
            <template #default="{ row }">
              <el-button link type="danger" size="small" @click="deleteUser(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="catModalVisible" title="新增预设文档分类" width="400px">
      <el-form label-width="90px">
        <el-form-item label="分类名称" required>
          <el-input v-model="catForm.name" />
        </el-form-item>
        <el-form-item label="必须上传">
          <el-switch v-model="catForm.is_required" />
        </el-form-item>
        <el-form-item label="排序号">
          <el-input-number v-model="catForm.sort_order" :min="1" :max="999" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="catModalVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCategory">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="userModalVisible" title="新增系统用户" width="460px">
      <el-form :model="userForm" label-width="90px">
        <el-form-item label="账号/工号" required>
          <el-input v-model="userForm.username" />
        </el-form-item>
        <el-form-item label="姓名" required>
          <el-input v-model="userForm.name" />
        </el-form-item>
        <el-form-item label="角色" required>
          <el-select v-model="userForm.role" style="width: 100%">
            <el-option label="教师" value="teacher" />
            <el-option label="学生" value="student" />
            <el-option label="教务员" value="admin" />
          </el-select>
        </el-form-item>
        <el-form-item label="初始密码">
          <el-input v-model="userForm.password" />
        </el-form-item>
        <el-form-item label="院系">
          <el-input v-model="userForm.department" />
        </el-form-item>
        <el-form-item v-if="userForm.role !== 'student'" label="职称">
          <el-input v-model="userForm.title" />
        </el-form-item>
        <el-form-item v-if="userForm.role === 'student'" label="班级">
          <el-input v-model="userForm.class_name" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="userModalVisible = false">取消</el-button>
        <el-button type="primary" @click="submitUser">确认创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import http from "../../api/http";
import { ROLE_LABEL_MAP } from "../../utils/format";

const activeTab = ref("yaml");
const cfg = ref(null);
const rawYaml = ref("");
const configPath = ref("");
const savingCfg = ref(false);

const globalTree = ref([]);
const catModalVisible = ref(false);
const catForm = reactive({ name: "", parent_id: null, is_required: true, sort_order: 30 });

const users = ref([]);
const userRoleFilter = ref("");
const userModalVisible = ref(false);
const userForm = reactive({
  username: "",
  name: "",
  role: "teacher",
  password: "123456",
  department: "计算机与软件工程学院",
  title: "",
  class_name: "",
});

async function loadConfig() {
  const res = await http.get("/config/workload");
  cfg.value = res.config;
  rawYaml.value = res.raw_yaml;
  configPath.value = res.config_path;
}

async function saveConfig() {
  savingCfg.value = true;
  try {
    const res = await http.put("/config/workload", cfg.value);
    cfg.value = res.config;
    rawYaml.value = res.raw_yaml;
    ElMessage.success("配置文件已保存并即时生效");
  } finally {
    savingCfg.value = false;
  }
}

async function loadCategories() {
  const res = await http.get("/doc-categories/tree");
  globalTree.value = res.tree || [];
}

function openCatModal(parentId) {
  catForm.name = "";
  catForm.parent_id = parentId;
  catForm.is_required = true;
  catModalVisible.value = true;
}

async function submitCategory() {
  if (!catForm.name.trim()) return;
  await http.post("/doc-categories", { ...catForm });
  ElMessage.success("预设分类已添加");
  catModalVisible.value = false;
  await loadCategories();
}

async function deleteCategory(row) {
  await ElMessageBox.confirm(`确认删除分类 [${row.name}] 吗？`, "删除分类", { type: "warning" });
  await http.delete(`/doc-categories/${row.id}`);
  ElMessage.success("已删除");
  await loadCategories();
}

async function loadUsers() {
  const params = userRoleFilter.value ? { role: userRoleFilter.value } : {};
  users.value = await http.get("/users", { params });
}

function openUserModal() {
  userForm.username = "";
  userForm.name = "";
  userForm.title = "";
  userForm.class_name = "";
  userModalVisible.value = true;
}

async function submitUser() {
  await http.post("/users", { ...userForm });
  ElMessage.success("用户创建成功");
  userModalVisible.value = false;
  await loadUsers();
}

async function deleteUser(row) {
  await ElMessageBox.confirm(`确认删除用户 ${row.name} (${row.username}) 吗？`, "删除用户", { type: "danger" });
  await http.delete(`/users/${row.id}`);
  ElMessage.success("用户已删除");
  await loadUsers();
}

onMounted(() => {
  loadConfig();
  loadCategories();
  loadUsers();
});
</script>

<style scoped>
.yaml-preview {
  background: #0f172a;
  color: #e2e8f0;
  padding: 14px;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.6;
  overflow-x: auto;
}
</style>
