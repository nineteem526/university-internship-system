<template>
  <div v-loading="loading">
    <div class="page-card" v-if="task">
      <div class="page-header" style="margin-bottom: 10px">
        <div>
          <div style="display: flex; align-items: center; gap: 10px; flex-wrap: wrap">
            <el-button size="small" @click="$router.push('/tasks')">← 返回列表</el-button>
            <h3 class="page-title">{{ task.course_name }}（{{ task.course_code }}）</h3>
            <el-tag :type="TASK_STATUS_MAP[task.status]?.type || 'info'">
              {{ TASK_STATUS_MAP[task.status]?.label || task.status }}
            </el-tag>
          </div>
          <div class="sub-text" style="margin-top: 8px">
            学期：{{ task.semester }} ｜ 班级：{{ task.class_name }}（计划 {{ task.student_count }} 人 / 名册 {{ task.student_actual_count }} 人）
            ｜ 周数：第 {{ task.start_week }} 周起共 {{ task.duration_weeks }} 周 ｜ 学分：{{ task.credits }}
            ｜ 负责教师：<strong>{{ task.responsible_teacher_name || "待审核" }}</strong>
            <template v-if="task.previous_task_summary">
              ｜ 关联上次任务：<strong>{{ task.previous_task_summary.semester }} {{ task.previous_task_summary.course_name }}</strong>
            </template>
          </div>
        </div>
        <div style="display: flex; gap: 8px">
          <el-button
            v-if="task.status === 'in_progress' && (auth.isAdmin || task.responsible_teacher_id === auth.user?.id)"
            type="success"
            @click="completeThisTask"
          >
            标记结课
          </el-button>
        </div>
      </div>
    </div>

    <div class="page-card" v-if="task">
      <el-tabs v-model="activeTab">
        <!-- Tab 1: 实习文档上传与管理 -->
        <el-tab-pane label="1. 实习文档管理" name="documents">
          <div class="tab-toolbar">
            <div class="sub-text">
              分类树支持多级子分类与「必须/可选」标记；教师新建的分类均自动设为「可选文档」。
              <span v-if="docTree.has_previous_task" style="color: #2563eb">
                已关联上次任务，可点击各分类右侧「上次关联任务文档」超链接查阅或继承。
              </span>
            </div>
            <div style="display: flex; gap: 8px">
              <el-button v-if="canEditDocs" size="small" @click="openNewCategoryDialog(null)">
                + 新建可选分类
              </el-button>
              <el-button v-if="canEditDocs" type="primary" size="small" @click="openUploadDialog(null)">
                上传实习文档
              </el-button>
            </div>
          </div>

          <div class="doc-tree-list">
            <div v-for="root in docTree.tree" :key="root.id" class="cat-group">
              <div class="cat-row cat-root">
                <div class="cat-left">
                  <strong>{{ root.name }}</strong>
                  <el-tag :type="root.is_required ? 'danger' : 'info'" size="small">
                    {{ root.is_required ? "必须" : "可选" }}
                  </el-tag>
                  <el-tag v-if="!root.is_system" type="warning" size="small">教师自建</el-tag>
                </div>
                <div class="cat-actions">
                  <a
                    v-if="docTree.has_previous_task && root.previous_documents.length"
                    href="javascript:void(0)"
                    class="prev-doc-link"
                    @click="openPrevDocsModal(root)"
                  >
                    上次关联任务文档 ({{ root.previous_documents.length }})
                  </a>
                  <el-button v-if="canEditDocs" link type="primary" size="small" @click="openNewCategoryDialog(root.id)">
                    + 子分类
                  </el-button>
                  <el-button v-if="canEditDocs" link type="primary" size="small" @click="openUploadDialog(root.id)">
                    上传到此处
                  </el-button>
                </div>
              </div>

              <div v-if="root.documents.length" class="doc-files-wrap">
                <div v-for="doc in root.documents" :key="doc.id" class="doc-file-item">
                  <span>{{ doc.file_name }}</span>
                  <span class="sub-text">{{ formatFileSize(doc.file_size) }} · {{ doc.uploader_name }} · {{ doc.uploaded_at }}</span>
                  <div style="margin-left: auto; display: flex; gap: 8px">
                    <el-button link type="primary" size="small" @click="downloadDoc(doc)">下载</el-button>
                    <el-button v-if="canEditDocs" link type="danger" size="small" @click="deleteDoc(doc)">删除</el-button>
                  </div>
                </div>
              </div>

              <!-- 子分类 -->
              <div v-for="child in root.children" :key="child.id" class="cat-child-block">
                <div class="cat-row cat-child">
                  <div class="cat-left">
                    <span>└─ {{ child.name }}</span>
                    <el-tag :type="child.is_required ? 'danger' : 'info'" size="small">
                      {{ child.is_required ? "必须" : "可选" }}
                    </el-tag>
                    <el-tag v-if="!child.is_system" type="warning" size="small">教师自建</el-tag>
                  </div>
                  <div class="cat-actions">
                    <a
                      v-if="docTree.has_previous_task"
                      href="javascript:void(0)"
                      class="prev-doc-link"
                      @click="openPrevDocsModal(child)"
                    >
                      上次关联任务文档 ({{ child.previous_documents.length }})
                    </a>
                    <el-button v-if="canEditDocs" link type="primary" size="small" @click="openUploadDialog(child.id)">
                      上传文档
                    </el-button>
                  </div>
                </div>
                <div v-if="child.documents.length" class="doc-files-wrap" style="margin-left: 24px">
                  <div v-for="doc in child.documents" :key="doc.id" class="doc-file-item">
                    <span>{{ doc.file_name }}</span>
                    <el-tag v-if="doc.source_doc_id" size="small" type="success">持续改进继承</el-tag>
                    <span class="sub-text">{{ formatFileSize(doc.file_size) }} · {{ doc.uploader_name }} · {{ doc.uploaded_at }}</span>
                    <div style="margin-left: auto; display: flex; gap: 8px">
                      <el-button link type="primary" size="small" @click="downloadDoc(doc)">下载</el-button>
                      <el-button v-if="canEditDocs" link type="danger" size="small" @click="deleteDoc(doc)">删除</el-button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <!-- Tab 2: 选择参与教师 -->
        <el-tab-pane label="2. 参与教师团队" name="participants">
          <el-alert
            v-if="!task.responsible_teacher_id"
            title="该任务尚未审核确定负责教师，请教务员先完成审核。"
            type="warning"
            :closable="false"
            style="margin-bottom: 14px"
          />
          <div v-else>
            <div style="margin-bottom: 16px">
              <div style="margin-bottom: 8px; font-weight: 600">
                负责教师：
                <el-tag type="success">{{ task.responsible_teacher_name }}</el-tag>
              </div>
              <div class="sub-text">任务负责教师（或教务员）可在此选择多名其他教师作为参与教师，保存后同步进入工作量分配名单。</div>
            </div>

            <el-form label-width="110px" style="max-width: 640px">
              <el-form-item label="选择参与教师">
                <el-select
                  v-model="selectedParticipantIds"
                  multiple
                  filterable
                  placeholder="请选择参与教师（可多选）"
                  style="width: 100%"
                  :disabled="!canManageParticipants"
                >
                  <el-option
                    v-for="t in otherTeachers"
                    :key="t.id"
                    :label="`${t.name} (${t.username}) - ${t.title || t.department}`"
                    :value="t.id"
                  />
                </el-select>
              </el-form-item>
              <el-form-item>
                <el-button
                  v-if="canManageParticipants"
                  type="primary"
                  :loading="savingParticipants"
                  @click="saveParticipants"
                >
                  保存参与教师名单
                </el-button>
              </el-form-item>
            </el-form>

            <el-table :data="task.participants" border stripe style="margin-top: 12px; max-width: 720px">
              <el-table-column prop="username" label="工号" width="110" />
              <el-table-column prop="name" label="姓名" width="110" />
              <el-table-column prop="title" label="职称" width="110" />
              <el-table-column prop="department" label="院系" min-width="160" />
              <el-table-column label="团队角色" width="120" align="center">
                <template #default="{ row }">
                  <el-tag :type="row.role_type === 'responsible' ? 'success' : 'primary'" size="small">
                    {{ row.role_type === "responsible" ? "负责教师" : "参与教师" }}
                  </el-tag>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-tab-pane>

        <!-- Tab 3: 学生考勤 -->
        <el-tab-pane label="3. 学生考勤" name="attendance">
          <div class="tab-toolbar">
            <div style="display: flex; gap: 10px; align-items: center; flex-wrap: wrap">
              <span>考勤日期：</span>
              <el-date-picker v-model="attDate" type="date" value-format="YYYY-MM-DD" style="width: 145px" />
              <span>场次：</span>
              <el-select v-model="attSession" style="width: 110px">
                <el-option label="上午" value="上午" />
                <el-option label="下午" value="下午" />
                <el-option label="晚间" value="晚间" />
                <el-option label="全天" value="全天" />
              </el-select>
              <el-button size="small" @click="setAllAttendance('present')">一键全员出勤</el-button>
              <el-button v-if="canEditDocs" type="primary" size="small" :loading="savingAtt" @click="saveAttendanceBatch">
                保存本次点名
              </el-button>
            </div>
            <el-button v-if="canEditDocs" size="small" @click="openStudentSyncDialog">维护学生名册 ({{ task.students?.length || 0 }})</el-button>
          </div>

          <el-table :data="attDraft" border stripe size="small" style="margin-bottom: 18px">
            <el-table-column prop="student_no" label="学号" width="120" />
            <el-table-column prop="student_name" label="姓名" width="100" />
            <el-table-column prop="class_name" label="班级" width="130" />
            <el-table-column label="本次考勤状态" min-width="330">
              <template #default="{ row }">
                <el-radio-group v-model="row.status" size="small">
                  <el-radio-button v-for="opt in ATTENDANCE_STATUS_OPTIONS" :key="opt.value" :value="opt.value">
                    {{ opt.label }}
                  </el-radio-button>
                </el-radio-group>
              </template>
            </el-table-column>
            <el-table-column label="备注" min-width="150">
              <template #default="{ row }">
                <el-input v-model="row.remark" size="small" placeholder="可选备注" />
              </template>
            </el-table-column>
          </el-table>

          <h4 style="margin: 12px 0 8px">学生累计考勤汇总（自动关联综合成绩）</h4>
          <el-table :data="attData.summaries" border stripe size="small">
            <el-table-column prop="student_no" label="学号" width="115" />
            <el-table-column prop="student_name" label="姓名" width="100" />
            <el-table-column prop="total_sessions" label="已点名次数" width="95" align="center" />
            <el-table-column prop="present_count" label="出勤" width="70" align="center" />
            <el-table-column prop="late_count" label="迟到" width="70" align="center" />
            <el-table-column prop="early_leave_count" label="早退" width="70" align="center" />
            <el-table-column prop="leave_count" label="请假" width="70" align="center" />
            <el-table-column prop="absent_count" label="缺勤" width="70" align="center" />
            <el-table-column label="出勤率" width="90" align="center">
              <template #default="{ row }">{{ row.attendance_rate }}%</template>
            </el-table-column>
            <el-table-column label="考勤得分" width="100" align="center">
              <template #default="{ row }">
                <strong>{{ row.attendance_score }}</strong>
                <el-tag v-if="row.absent_warning" type="danger" size="small" style="margin-left: 4px">缺勤预警</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- Tab 4: 成绩评定 -->
        <el-tab-pane label="4. 成绩评定" name="grades">
          <div class="tab-toolbar">
            <div class="sub-text">
              综合成绩计算公式：<strong>实习成绩 × {{ gradeWeights.internship }} + 考勤得分 × {{ gradeWeights.attendance }}</strong>
              （当前均分：<strong>{{ gradeStats.avg_final_score }}</strong>，及格率：<strong>{{ gradeStats.pass_rate }}%</strong>）
            </div>
            <div style="display: flex; gap: 8px">
              <el-button size="small" @click="exportGrades">导出综合成绩 Excel</el-button>
              <el-button v-if="canEditDocs" type="primary" size="small" :loading="savingGrades" @click="saveGrades">
                保存并生成综合成绩
              </el-button>
            </div>
          </div>

          <el-table :data="gradeRows" border stripe>
            <el-table-column prop="student_no" label="学号" width="120" />
            <el-table-column prop="student_name" label="姓名" width="100" />
            <el-table-column prop="class_name" label="班级" width="130" />
            <el-table-column prop="attendance_score" label="考勤得分" width="95" align="center" />
            <el-table-column label="实习成绩 (0-100)" width="150" align="center">
              <template #default="{ row }">
                <el-input-number
                  v-model="row.internship_score"
                  :min="0"
                  :max="100"
                  :precision="1"
                  size="small"
                  style="width: 120px"
                  @change="recalcPreviewGrade(row)"
                />
              </template>
            </el-table-column>
            <el-table-column label="综合成绩" width="100" align="center">
              <template #default="{ row }">
                <strong>{{ row.final_score ?? "-" }}</strong>
              </template>
            </el-table-column>
            <el-table-column label="等级" width="90" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.grade_level" :type="row.grade_level === '不及格' ? 'danger' : 'success'" size="small">
                  {{ row.grade_level }}
                </el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="教师评语" min-width="200">
              <template #default="{ row }">
                <el-input v-model="row.comment" size="small" placeholder="录入实习评价" />
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- Tab 5: 工作量分配 -->
        <el-tab-pane label="5. 工作量分配" name="workload">
          <div v-if="workloadPreview">
            <el-alert type="info" :closable="false" style="margin-bottom: 14px">
              <template #title>
                配置文件参数与公式推导（读取自 workload_config.yaml）
              </template>
              <div>
                课程类别：<strong>{{ workloadPreview.course_category }}</strong>（标准班人数 N = <strong>{{ workloadPreview.calculated.standard_n }}</strong>）
                ｜ 实习环节：<strong>{{ workloadPreview.internship_type }}</strong>
              </div>
              <div style="margin-top: 4px; font-size: 15px">
                核定任务总工作量：<strong>{{ workloadPreview.calculated.formula_desc }}</strong>
              </div>
            </el-alert>

            <div class="tab-toolbar">
              <div class="sub-text">
                当前教师个人工作量合计：
                <strong :style="{ color: Math.abs(workloadSum - workloadPreview.calculated.total_workload) <= 0.02 ? '#16a34a' : '#dc2626' }">
                  {{ workloadSum.toFixed(2) }}
                </strong>
                / {{ workloadPreview.calculated.total_workload.toFixed(2) }}
              </div>
              <div style="display: flex; gap: 8px">
                <el-button size="small" @click="resetEvenSplit">按人数均分</el-button>
                <el-button size="small" @click="exportTaskWorkload">导出本任务工作量表</el-button>
                <el-button
                  v-if="canManageParticipants"
                  type="primary"
                  size="small"
                  :loading="savingWorkload"
                  @click="generateWorkload"
                >
                  生成并保存工作量分配表
                </el-button>
              </div>
            </div>

            <el-table :data="workloadItems" border stripe style="margin-bottom: 14px">
              <el-table-column prop="teacher_name" label="指导教师" width="140" />
              <el-table-column label="任务角色" width="120" align="center">
                <template #default="{ row }">
                  <el-tag :type="row.role_type === 'responsible' ? 'success' : 'primary'" size="small">
                    {{ row.role_type === "responsible" ? "负责教师" : "参与教师" }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="分配比例" width="110" align="center">
                <template #default="{ row }">
                  {{ workloadPreview.calculated.total_workload > 0 ? ((row.personal_workload / workloadPreview.calculated.total_workload) * 100).toFixed(1) : 0 }}%
                </template>
              </el-table-column>
              <el-table-column label="个人工作量（可微调）" width="190" align="center">
                <template #default="{ row }">
                  <el-input-number v-model="row.personal_workload" :min="0" :max="1000" :precision="2" :step="0.5" size="small" />
                </template>
              </el-table-column>
              <el-table-column label="备注" min-width="200">
                <template #default="{ row }">
                  <el-input v-model="row.remark" size="small" placeholder="分摊说明（可选）" />
                </template>
              </el-table-column>
            </el-table>

            <el-input v-model="workloadRemark" placeholder="工作量分配表整体备注" style="max-width: 520px" />
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- 新建可选文档分类弹窗 -->
    <el-dialog v-model="newCatVisible" title="新建文档分类（教师新建默认为可选）" width="420px">
      <el-form label-width="95px">
        <el-form-item label="分类名称" required>
          <el-input v-model="newCatForm.name" placeholder="例如：企业调研报告、演示视频" />
        </el-form-item>
        <el-form-item v-if="auth.isAdmin" label="必须文档">
          <el-switch v-model="newCatForm.is_required" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="newCatVisible = false">取消</el-button>
        <el-button type="primary" @click="submitNewCategory">确定创建</el-button>
      </template>
    </el-dialog>

    <!-- 上传文档弹窗 -->
    <el-dialog v-model="uploadVisible" title="上传实习文档" width="480px">
      <el-form label-width="105px">
        <el-form-item label="归属分类">
          <el-select v-model="uploadForm.category_id" placeholder="选择已有分类" clearable style="width: 100%">
            <el-option v-for="c in flatCategories" :key="c.id" :label="c.label" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="或新建分类">
          <el-input v-model="uploadForm.new_category_name" placeholder="若不选已有分类，可填新分类名（自动归为可选）" />
        </el-form-item>
        <el-form-item label="选择文件" required>
          <input type="file" @change="onFilePicked" />
        </el-form-item>
        <el-form-item label="文档备注">
          <el-input v-model="uploadForm.remark" placeholder="例如：v2 持续改进修订版" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="uploadVisible = false">取消</el-button>
        <el-button type="primary" :loading="uploading" @click="submitUpload">确认上传</el-button>
      </template>
    </el-dialog>

    <!-- 上次关联任务文档弹窗 -->
    <el-dialog v-model="prevDocsVisible" :title="`上次关联任务文档 — ${prevModalCat?.name || ''}`" width="660px">
      <p class="sub-text" style="margin-top: 0">
        可下载查看上一年同课程文档并在其基础上修订，或点击「一键继承到本次任务」直接复用至当前目录。
      </p>
      <el-table :data="prevModalDocs" border stripe size="small">
        <el-table-column prop="file_name" label="文档名称" min-width="220" />
        <el-table-column prop="uploader_name" label="原上传者" width="95" />
        <el-table-column prop="uploaded_at" label="上传时间" width="150" />
        <el-table-column label="操作" width="180" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="downloadDoc(row)">下载</el-button>
            <el-button v-if="canEditDocs" link type="success" size="small" @click="copyFromPrev(row)">
              一键继承到本次
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>

    <!-- 维护学生名册弹窗 -->
    <el-dialog v-model="stuSyncVisible" title="维护本任务参训学生名册" width="500px">
      <el-select v-model="pickedStudentIds" multiple filterable style="width: 100%" placeholder="选择参训学生">
        <el-option
          v-for="s in allStudents"
          :key="s.id"
          :label="`${s.username} ${s.name} (${s.class_name})`"
          :value="s.id"
        />
      </el-select>
      <template #footer>
        <el-button @click="stuSyncVisible = false">取消</el-button>
        <el-button type="primary" @click="saveTaskStudents">保存学生名册</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import http, { downloadFile } from "../../api/http";
import { useAuthStore } from "../../stores/auth";
import { ATTENDANCE_STATUS_OPTIONS, TASK_STATUS_MAP, formatFileSize } from "../../utils/format";

const route = useRoute();
const auth = useAuthStore();
const taskId = computed(() => Number(route.params.id));

const loading = ref(false);
const activeTab = ref("documents");
const task = ref(null);

// Docs
const docTree = ref({ has_previous_task: false, tree: [], all_previous_documents: [] });
const newCatVisible = ref(false);
const newCatForm = reactive({ name: "", parent_id: null, is_required: false });
const uploadVisible = ref(false);
const uploading = ref(false);
const uploadForm = reactive({ category_id: null, new_category_name: "", remark: "", file: null });
const prevDocsVisible = ref(false);
const prevModalCat = ref(null);
const prevModalDocs = ref([]);

// Participants
const allTeachers = ref([]);
const selectedParticipantIds = ref([]);
const savingParticipants = ref(false);

// Attendance
const attData = ref({ sessions: [], summaries: [] });
const attDate = ref(new Date().toISOString().slice(0, 10));
const attSession = ref("上午");
const attDraft = ref([]);
const savingAtt = ref(false);
const stuSyncVisible = ref(false);
const allStudents = ref([]);
const pickedStudentIds = ref([]);

// Grades
const gradeRows = ref([]);
const gradeWeights = ref({ internship: 0.8, attendance: 0.2 });
const gradeStats = ref({ avg_final_score: 0, pass_rate: 0 });
const savingGrades = ref(false);

// Workload
const workloadPreview = ref(null);
const workloadItems = ref([]);
const workloadRemark = ref("");
const savingWorkload = ref(false);

const canEditDocs = computed(() => {
  if (!task.value) return false;
  if (auth.isAdmin) return true;
  return Boolean(task.value.is_my_task);
});

const canManageParticipants = computed(() => {
  if (!task.value) return false;
  return auth.isAdmin || task.value.responsible_teacher_id === auth.user?.id;
});

const otherTeachers = computed(() =>
  allTeachers.value.filter((t) => t.id !== task.value?.responsible_teacher_id)
);

const flatCategories = computed(() => {
  const res = [];
  const walk = (nodes, prefix = "") => {
    for (const n of nodes || []) {
      res.push({ id: n.id, label: `${prefix}${n.name} (${n.is_required ? "必须" : "可选"})` });
      if (n.children?.length) walk(n.children, `${prefix}　`);
    }
  };
  walk(docTree.value.tree);
  return res;
});

const workloadSum = computed(() =>
  workloadItems.value.reduce((acc, it) => acc + Number(it.personal_workload || 0), 0)
);

async function loadAll() {
  loading.value = true;
  try {
    const [tRes, treeRes, teachersRes, attRes, wlRes] = await Promise.all([
      http.get(`/tasks/${taskId.value}`),
      http.get("/doc-categories/tree", { params: { task_id: taskId.value } }),
      http.get("/teachers"),
      http.get(`/tasks/${taskId.value}/attendance`),
      http.get(`/tasks/${taskId.value}/workload/preview`),
    ]);
    task.value = tRes;
    docTree.value = treeRes;
    allTeachers.value = teachersRes;
    selectedParticipantIds.value = (tRes.participants || [])
      .filter((p) => p.role_type !== "responsible")
      .map((p) => p.teacher_id);

    attData.value = attRes;
    attDraft.value = (tRes.students || []).map((s) => ({
      student_id: s.student_id,
      student_no: s.student_no,
      student_name: s.student_name,
      class_name: s.class_name,
      status: "present",
      remark: "",
    }));

    const gradesRes = await http.get(`/tasks/${taskId.value}/grades`);
    gradeRows.value = gradesRes.rows;
    gradeWeights.value = gradesRes.grade_weights;
    gradeStats.value = gradesRes.stats;

    workloadPreview.value = wlRes;
    if (wlRes.saved_allocation) {
      workloadItems.value = wlRes.saved_allocation.items.map((it) => ({ ...it }));
      workloadRemark.value = wlRes.saved_allocation.remark || "";
    } else {
      workloadItems.value = (wlRes.default_items || []).map((it) => ({ ...it }));
      workloadRemark.value = "";
    }
  } finally {
    loading.value = false;
  }
}

async function completeThisTask() {
  await ElMessageBox.confirm("确认将该实习任务标记为已结课？", "确认结课");
  await http.post(`/tasks/${taskId.value}/complete`);
  ElMessage.success("已标记结课");
  await loadAll();
}

function openNewCategoryDialog(parentId) {
  newCatForm.name = "";
  newCatForm.parent_id = parentId;
  newCatForm.is_required = false;
  newCatVisible.value = true;
}

async function submitNewCategory() {
  if (!newCatForm.name.trim()) {
    ElMessage.warning("请输入分类名称");
    return;
  }
  await http.post("/doc-categories", {
    name: newCatForm.name.trim(),
    parent_id: newCatForm.parent_id,
    is_required: auth.isAdmin ? newCatForm.is_required : false,
    task_id: taskId.value,
  });
  ElMessage.success("分类创建成功");
  newCatVisible.value = false;
  docTree.value = await http.get("/doc-categories/tree", { params: { task_id: taskId.value } });
}

function openUploadDialog(categoryId) {
  uploadForm.category_id = categoryId;
  uploadForm.new_category_name = "";
  uploadForm.remark = "";
  uploadForm.file = null;
  uploadVisible.value = true;
}

function onFilePicked(e) {
  uploadForm.file = e.target.files?.[0] || null;
}

async function submitUpload() {
  if (!uploadForm.file) {
    ElMessage.warning("请选择待上传文件");
    return;
  }
  if (!uploadForm.category_id && !uploadForm.new_category_name.trim()) {
    ElMessage.warning("请选择文档分类或填写新分类名称");
    return;
  }
  const fd = new FormData();
  fd.append("file", uploadForm.file);
  if (uploadForm.new_category_name.trim()) {
    fd.append("new_category_name", uploadForm.new_category_name.trim());
  } else {
    fd.append("category_id", String(uploadForm.category_id));
  }
  fd.append("remark", uploadForm.remark);

  uploading.value = true;
  try {
    await http.post(`/tasks/${taskId.value}/documents/upload`, fd);
    ElMessage.success("文档上传成功");
    uploadVisible.value = false;
    docTree.value = await http.get("/doc-categories/tree", { params: { task_id: taskId.value } });
  } finally {
    uploading.value = false;
  }
}

function openPrevDocsModal(catNode) {
  prevModalCat.value = catNode;
  prevModalDocs.value = catNode.previous_documents?.length
    ? catNode.previous_documents
    : docTree.value.all_previous_documents || [];
  prevDocsVisible.value = true;
}

async function copyFromPrev(doc) {
  await http.post(`/tasks/${taskId.value}/documents/copy-from-previous`, {
    source_doc_id: doc.id,
    target_category_id: prevModalCat.value?.id || null,
  });
  ElMessage.success(`已将《${doc.file_name}》继承到本次任务`);
  prevDocsVisible.value = false;
  docTree.value = await http.get("/doc-categories/tree", { params: { task_id: taskId.value } });
}

async function downloadDoc(doc) {
  await downloadFile(`/documents/${doc.id}/download`, doc.file_name);
}

async function deleteDoc(doc) {
  await ElMessageBox.confirm(`确认删除文档《${doc.file_name}》吗？`, "删除文档", { type: "warning" });
  await http.delete(`/documents/${doc.id}`);
  ElMessage.success("文档已删除");
  docTree.value = await http.get("/doc-categories/tree", { params: { task_id: taskId.value } });
}

async function saveParticipants() {
  savingParticipants.value = true;
  try {
    await http.put(`/tasks/${taskId.value}/participants`, {
      participant_teacher_ids: selectedParticipantIds.value,
    });
    ElMessage.success("参与教师名单已更新");
    await loadAll();
  } finally {
    savingParticipants.value = false;
  }
}

function setAllAttendance(status) {
  for (const row of attDraft.value) row.status = status;
}

async function saveAttendanceBatch() {
  if (!attDraft.value.length) {
    ElMessage.warning("请先维护参训学生名册");
    return;
  }
  savingAtt.value = true;
  try {
    await http.post(`/tasks/${taskId.value}/attendance/batch`, {
      attendance_date: attDate.value,
      session_label: attSession.value,
      records: attDraft.value.map((r) => ({
        student_id: r.student_id,
        status: r.status,
        remark: r.remark,
      })),
    });
    ElMessage.success("考勤已保存并自动同步成绩");
    await loadAll();
  } finally {
    savingAtt.value = false;
  }
}

async function openStudentSyncDialog() {
  allStudents.value = await http.get("/students");
  pickedStudentIds.value = (task.value?.students || []).map((s) => s.student_id);
  stuSyncVisible.value = true;
}

async function saveTaskStudents() {
  await http.put(`/tasks/${taskId.value}/students`, { student_ids: pickedStudentIds.value });
  ElMessage.success("学生名册已更新");
  stuSyncVisible.value = false;
  await loadAll();
}

function recalcPreviewGrade(row) {
  if (row.internship_score === null || row.internship_score === undefined) return;
  const f =
    Number(row.internship_score) * gradeWeights.value.internship +
    Number(row.attendance_score) * gradeWeights.value.attendance;
  row.final_score = Number(f.toFixed(2));
  row.grade_level = f >= 90 ? "优秀" : f >= 80 ? "良好" : f >= 70 ? "中等" : f >= 60 ? "及格" : "不及格";
}

async function saveGrades() {
  const validRows = gradeRows.value.filter(
    (r) => r.internship_score !== null && r.internship_score !== undefined
  );
  if (!validRows.length) {
    ElMessage.warning("请至少为一名学生录入实习成绩");
    return;
  }
  savingGrades.value = true;
  try {
    const res = await http.post(`/tasks/${taskId.value}/grades/batch`, {
      grades: validRows.map((r) => ({
        student_id: r.student_id,
        internship_score: Number(r.internship_score),
        comment: r.comment || "",
      })),
    });
    gradeRows.value = res.rows;
    gradeStats.value = res.stats;
    ElMessage.success("综合成绩已保存");
  } finally {
    savingGrades.value = false;
  }
}

async function exportGrades() {
  await downloadFile(`/tasks/${taskId.value}/grades/export`, `${task.value.course_name}_成绩表.xlsx`);
}

function resetEvenSplit() {
  if (!workloadItems.value.length || !workloadPreview.value) return;
  const total = Number(workloadPreview.value.calculated.total_workload);
  const n = workloadItems.value.length;
  const base = Number((total / n).toFixed(2));
  let acc = 0;
  workloadItems.value.forEach((it, idx) => {
    if (idx === n - 1) {
      it.personal_workload = Number((total - acc).toFixed(2));
    } else {
      it.personal_workload = base;
      acc += base;
    }
  });
}

async function generateWorkload() {
  savingWorkload.value = true;
  try {
    await http.post(`/tasks/${taskId.value}/workload/generate`, {
      remark: workloadRemark.value,
      items: workloadItems.value.map((it) => ({
        teacher_id: it.teacher_id,
        role_type: it.role_type,
        personal_workload: Number(it.personal_workload),
        remark: it.remark || "",
      })),
    });
    ElMessage.success("工作量分配表已生成并保存");
    await loadAll();
  } finally {
    savingWorkload.value = false;
  }
}

async function exportTaskWorkload() {
  await downloadFile(`/workloads/export?task_id=${taskId.value}`, `${task.value.course_name}_工作量分配表.xlsx`);
}

onMounted(loadAll);
</script>

<style scoped>
.tab-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
}

.cat-group {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  margin-bottom: 12px;
  overflow: hidden;
}

.cat-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 14px;
  flex-wrap: wrap;
  gap: 8px;
}

.cat-root {
  background: #f8fafc;
}

.cat-child-block {
  border-top: 1px dashed #e2e8f0;
}

.cat-child {
  padding-left: 26px;
}

.cat-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.cat-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.prev-doc-link {
  color: #2563eb;
  font-size: 13px;
  text-decoration: underline;
}

.doc-files-wrap {
  padding: 6px 14px 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.doc-file-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 10px;
  background: #f8fafc;
  border-radius: 6px;
  font-size: 13px;
}
</style>
