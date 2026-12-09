import copy
import os
import shutil
from pathlib import Path
from typing import Any, Dict

import yaml

from .settings import load_app_env

load_app_env()

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "workload_config.yaml"
CONFIG_PATH = Path(os.environ.get("WORKLOAD_CONFIG_PATH", str(DEFAULT_CONFIG_PATH)))


def get_config_path() -> Path:
    env_path = os.environ.get("WORKLOAD_CONFIG_PATH", "").strip()
    target = Path(env_path) if env_path else CONFIG_PATH
    if not target.exists() and DEFAULT_CONFIG_PATH.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DEFAULT_CONFIG_PATH, target)
    return target


def validate_config(data: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("配置根节点必须是对象")

    standard_class_size = data.get("standard_class_size")
    if not isinstance(standard_class_size, dict) or not standard_class_size:
        raise ValueError("standard_class_size 不能为空")
    clean_n: Dict[str, int] = {}
    for k, v in standard_class_size.items():
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
            raise ValueError(f"课程类别 [{k}] 的标准班人数 N 必须大于 0")
        clean_n[str(k)] = int(v) if float(v).is_integer() else float(v)

    type_rules = data.get("internship_type_rules")
    if not isinstance(type_rules, dict) or not type_rules:
        raise ValueError("internship_type_rules 不能为空")
    clean_rules: Dict[str, Dict[str, Any]] = {}
    for k, rule in type_rules.items():
        if not isinstance(rule, dict):
            raise ValueError(f"实习环节 [{k}] 规则必须为对象")
        mode = rule.get("mode")
        factor = rule.get("factor")
        if mode not in ("ratio", "fixed"):
            raise ValueError(f"实习环节 [{k}] 的 mode 必须为 ratio 或 fixed")
        if not isinstance(factor, (int, float)) or isinstance(factor, bool) or factor <= 0:
            raise ValueError(f"实习环节 [{k}] 的 factor 必须大于 0")
        clean_rules[str(k)] = {
            "mode": mode,
            "factor": float(factor) if not float(factor).is_integer() else int(factor),
        }

    attendance_rules = data.get("attendance_rules")
    if not isinstance(attendance_rules, dict):
        raise ValueError("attendance_rules 不能为空")
    base_score = attendance_rules.get("base_score", 100)
    if not isinstance(base_score, (int, float)) or isinstance(base_score, bool) or base_score <= 0:
        raise ValueError("考勤基础分 base_score 必须大于 0")
    deductions = attendance_rules.get("deductions")
    if not isinstance(deductions, dict):
        raise ValueError("attendance_rules.deductions 不能为空")
    required_statuses = ("present", "late", "early_leave", "leave", "absent")
    clean_deductions: Dict[str, float] = {}
    for st in required_statuses:
        val = deductions.get(st, 0)
        if not isinstance(val, (int, float)) or isinstance(val, bool) or val < 0:
            raise ValueError(f"考勤状态 [{st}] 扣分不能为负数")
        clean_deductions[st] = int(val) if float(val).is_integer() else float(val)
    warn_ratio = attendance_rules.get("absent_warning_ratio", 0.333)
    if not isinstance(warn_ratio, (int, float)) or isinstance(warn_ratio, bool) or not (0 <= warn_ratio <= 1):
        raise ValueError("缺勤预警比例 absent_warning_ratio 必须在 0 到 1 之间")

    grade_weights = data.get("grade_weights")
    if not isinstance(grade_weights, dict):
        raise ValueError("grade_weights 不能为空")
    w_intern = grade_weights.get("internship")
    w_attend = grade_weights.get("attendance")
    if (
        not isinstance(w_intern, (int, float))
        or not isinstance(w_attend, (int, float))
        or isinstance(w_intern, bool)
        or isinstance(w_attend, bool)
        or w_intern < 0
        or w_attend < 0
    ):
        raise ValueError("成绩权重必须为非负数")
    if abs((float(w_intern) + float(w_attend)) - 1.0) > 1e-4:
        raise ValueError("实习成绩权重与考勤成绩权重之和必须等于 1.0")

    return {
        "standard_class_size": clean_n,
        "internship_type_rules": clean_rules,
        "attendance_rules": {
            "base_score": int(base_score) if float(base_score).is_integer() else float(base_score),
            "deductions": clean_deductions,
            "absent_warning_ratio": float(warn_ratio),
        },
        "grade_weights": {
            "internship": round(float(w_intern), 4),
            "attendance": round(float(w_attend), 4),
        },
    }


def get_config() -> Dict[str, Any]:
    path = get_config_path()
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return validate_config(copy.deepcopy(data))


def save_config(data: Dict[str, Any]) -> Dict[str, Any]:
    clean = validate_config(data)
    path = get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(clean, f, allow_unicode=True, sort_keys=False, indent=2)
    return clean


def get_raw_yaml() -> str:
    path = get_config_path()
    with open(path, "r", encoding="utf-8") as f:
        return f.read()
