-- 高校实习管理系统 MySQL 8.0 数据库建表脚本
-- 兼容 ORM 模型，可通过环境变量 DATABASE_URL=mysql+pymysql://user:pass@localhost:3306/internship_db 一键切换

CREATE DATABASE IF NOT EXISTS `internship_db`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `internship_db`;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- 1. 用户表（教务员 / 教师 / 学生）
DROP TABLE IF EXISTS `workload_items`;
DROP TABLE IF EXISTS `workload_allocations`;
DROP TABLE IF EXISTS `student_grades`;
DROP TABLE IF EXISTS `attendance_records`;
DROP TABLE IF EXISTS `task_students`;
DROP TABLE IF EXISTS `task_documents`;
DROP TABLE IF EXISTS `doc_categories`;
DROP TABLE IF EXISTS `task_participants`;
DROP TABLE IF EXISTS `task_signups`;
DROP TABLE IF EXISTS `internship_tasks`;
DROP TABLE IF EXISTS `users`;

CREATE TABLE `users` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `username` VARCHAR(64) NOT NULL COMMENT '登录账号/工号/学号',
  `password_hash` VARCHAR(255) NOT NULL COMMENT 'bcrypt密码哈希',
  `name` VARCHAR(64) NOT NULL COMMENT '真实姓名',
  `role` VARCHAR(20) NOT NULL COMMENT '角色: admin/teacher/student',
  `department` VARCHAR(128) NOT NULL DEFAULT '计算机与软件工程学院' COMMENT '所属院系/部门',
  `title` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '职称/职务',
  `phone` VARCHAR(32) NOT NULL DEFAULT '' COMMENT '联系电话',
  `email` VARCHAR(128) NOT NULL DEFAULT '' COMMENT '电子邮箱',
  `class_name` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '所属班级（学生）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_users_username` (`username`),
  KEY `idx_users_role` (`role`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统用户表';

-- 2. 实习任务表
CREATE TABLE `internship_tasks` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `semester` VARCHAR(32) NOT NULL COMMENT '开设学期，如 2026-2027-1',
  `course_code` VARCHAR(32) NOT NULL COMMENT '课程编号',
  `course_name` VARCHAR(128) NOT NULL COMMENT '课程名称',
  `course_nature` VARCHAR(64) NOT NULL DEFAULT '实践必修课' COMMENT '课程性质',
  `course_category` VARCHAR(128) NOT NULL COMMENT '课程类别（对应表2标准班人数N）',
  `internship_type` VARCHAR(128) NOT NULL COMMENT '实习环节类型（对应表1计算公式）',
  `credits` DOUBLE NOT NULL DEFAULT 1.0 COMMENT '学分',
  `class_name` VARCHAR(128) NOT NULL COMMENT '授课班级/合班信息',
  `student_count` INT NOT NULL COMMENT '学生人数',
  `start_week` INT NOT NULL DEFAULT 1 COMMENT '起始周',
  `duration_weeks` INT NOT NULL DEFAULT 1 COMMENT '持续周数',
  `requirements` TEXT COMMENT '具体要求',
  `remark` TEXT COMMENT '备注',
  `signup_deadline` DATETIME NOT NULL COMMENT '任务报名截止日期',
  `previous_task_id` INT DEFAULT NULL COMMENT '关联的上一次实习任务ID',
  `responsible_teacher_id` INT DEFAULT NULL COMMENT '审核选定的负责教师ID',
  `status` VARCHAR(32) NOT NULL DEFAULT 'open_signup' COMMENT 'open_signup/pending_audit/in_progress/completed',
  `created_by` INT DEFAULT NULL COMMENT '发布教务员ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_tasks_semester` (`semester`),
  KEY `idx_tasks_course_code` (`course_code`),
  KEY `idx_tasks_status` (`status`),
  CONSTRAINT `fk_tasks_prev` FOREIGN KEY (`previous_task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_tasks_resp_teacher` FOREIGN KEY (`responsible_teacher_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_tasks_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='实习任务表';

-- 3. 教师报名记录表
CREATE TABLE `task_signups` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `task_id` INT NOT NULL,
  `teacher_id` INT NOT NULL,
  `note` TEXT COMMENT '报名说明/教学优势',
  `status` VARCHAR(32) NOT NULL DEFAULT 'applied' COMMENT 'applied/selected/rejected/cancelled',
  `applied_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `audited_at` DATETIME DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_signup_task_teacher` (`task_id`, `teacher_id`),
  CONSTRAINT `fk_signup_task` FOREIGN KEY (`task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_signup_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='实习任务教师报名表';

-- 4. 实习参与教师表
CREATE TABLE `task_participants` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `task_id` INT NOT NULL,
  `teacher_id` INT NOT NULL,
  `role_type` VARCHAR(32) NOT NULL DEFAULT 'participant' COMMENT 'responsible/participant',
  `added_by` INT DEFAULT NULL,
  `added_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_participant_task_teacher` (`task_id`, `teacher_id`),
  CONSTRAINT `fk_part_task` FOREIGN KEY (`task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_part_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_part_adder` FOREIGN KEY (`added_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='任务指导教师团队表';

-- 5. 实习文档分类树表
CREATE TABLE `doc_categories` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(128) NOT NULL COMMENT '分类名称',
  `parent_id` INT DEFAULT NULL COMMENT '父分类ID',
  `is_required` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否必须文档(1必须/0可选)',
  `is_system` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否教务员预设(1是/0教师新建)',
  `task_id` INT DEFAULT NULL COMMENT '所属任务ID（全局预设为NULL）',
  `sort_order` INT NOT NULL DEFAULT 100,
  `created_by` INT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_cat_parent` FOREIGN KEY (`parent_id`) REFERENCES `doc_categories` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_cat_task` FOREIGN KEY (`task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_cat_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='实习文档多级分类表';

-- 6. 实习文档表
CREATE TABLE `task_documents` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `task_id` INT NOT NULL,
  `category_id` INT NOT NULL,
  `uploader_id` INT DEFAULT NULL,
  `file_name` VARCHAR(255) NOT NULL,
  `stored_path` VARCHAR(512) NOT NULL,
  `file_size` INT NOT NULL DEFAULT 0,
  `mime_type` VARCHAR(128) NOT NULL DEFAULT 'application/octet-stream',
  `source_doc_id` INT DEFAULT NULL COMMENT '若继承自上次任务文档则记录源文档ID',
  `remark` TEXT,
  `uploaded_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_doc_task` FOREIGN KEY (`task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_doc_cat` FOREIGN KEY (`category_id`) REFERENCES `doc_categories` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_doc_uploader` FOREIGN KEY (`uploader_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='实习文档文件表';

-- 7. 任务学生名册表
CREATE TABLE `task_students` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `task_id` INT NOT NULL,
  `student_id` INT NOT NULL,
  `student_no` VARCHAR(64) NOT NULL,
  `student_name` VARCHAR(64) NOT NULL,
  `class_name` VARCHAR(64) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_task_student` (`task_id`, `student_id`),
  CONSTRAINT `fk_ts_task` FOREIGN KEY (`task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_ts_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='实习任务学生名单表';

-- 8. 学生考勤记录表
CREATE TABLE `attendance_records` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `task_id` INT NOT NULL,
  `student_id` INT NOT NULL,
  `attendance_date` VARCHAR(20) NOT NULL COMMENT 'YYYY-MM-DD',
  `session_label` VARCHAR(64) NOT NULL DEFAULT '上午' COMMENT '考勤场次',
  `status` VARCHAR(20) NOT NULL DEFAULT 'present' COMMENT 'present/late/early_leave/leave/absent',
  `remark` TEXT,
  `recorded_by` INT DEFAULT NULL,
  `recorded_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attendance_slot` (`task_id`, `student_id`, `attendance_date`, `session_label`),
  CONSTRAINT `fk_att_task` FOREIGN KEY (`task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_att_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_att_recorder` FOREIGN KEY (`recorded_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='学生考勤记录表';

-- 9. 学生成绩表
CREATE TABLE `student_grades` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `task_id` INT NOT NULL,
  `student_id` INT NOT NULL,
  `internship_score` DOUBLE NOT NULL COMMENT '实习表现成绩',
  `attendance_score` DOUBLE NOT NULL COMMENT '考勤折算成绩',
  `final_score` DOUBLE NOT NULL COMMENT '加权综合成绩',
  `grade_level` VARCHAR(16) NOT NULL COMMENT '五级等级',
  `comment` TEXT,
  `updated_by` INT DEFAULT NULL,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_grade_task_student` (`task_id`, `student_id`),
  CONSTRAINT `fk_grade_task` FOREIGN KEY (`task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_grade_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_grade_updater` FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='学生实习综合成绩表';

-- 10. 工作量分配主表
CREATE TABLE `workload_allocations` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `task_id` INT NOT NULL,
  `total_workload` DOUBLE NOT NULL COMMENT '任务实践工作总量',
  `standard_n` DOUBLE NOT NULL COMMENT '读取自配置文件的标准班人数N',
  `formula_desc` VARCHAR(255) NOT NULL COMMENT '公式推导表达式',
  `remark` TEXT,
  `generated_by` INT DEFAULT NULL,
  `generated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_workload_task` (`task_id`),
  CONSTRAINT `fk_alloc_task` FOREIGN KEY (`task_id`) REFERENCES `internship_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_alloc_gen` FOREIGN KEY (`generated_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='教学工作量分配主表';

-- 11. 教师个人工作量明细表
CREATE TABLE `workload_items` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `allocation_id` INT NOT NULL,
  `teacher_id` INT NOT NULL,
  `role_type` VARCHAR(32) NOT NULL DEFAULT 'participant',
  `ratio` DOUBLE NOT NULL DEFAULT 1.0 COMMENT '分配比例',
  `personal_workload` DOUBLE NOT NULL COMMENT '个人工作量',
  `remark` TEXT,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_witem_alloc` FOREIGN KEY (`allocation_id`) REFERENCES `workload_allocations` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_witem_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='教师个人工作量明细表';

SET FOREIGN_KEY_CHECKS = 1;
