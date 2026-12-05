# -*- coding: utf-8 -*-
"""
前后端数据桥接层（赵殷昊维护）。
统一封装对李政 core/ 模块的调用，使用基于项目根目录的绝对数据库路径；
内置基于 SQLite 文件 mtime_ns 与写版本号的内存读缓存（零脏读、大幅降低重复 I/O）；
提供遗忘曲线按已过天数对齐、跨学科资源归类、CRUD 删除与演示库重置等能力。
所有自定义函数严格以 _zyh 结尾。
"""

from collections import OrderedDict
from contextlib import closing
from datetime import date, datetime
import json
import logging
import os
import sqlite3
from typing import Any

from services.mock_provider import (
    get_demo_subjects_zyh,
    get_mock_nodes_zyh,
    get_mock_plan_zyh,
    get_mock_quiz_history_zyh,
    get_mock_resources_zyh,
    get_mock_retention_curve_zyh,
)

LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(PROJECT_ROOT, "data", "study_planner.db")

# SM-2 与遗忘曲线可视化关键阈值常量（与 core/forgetting.py 契约保持一致）
RETENTION_ALERT_THRESHOLD = 70
QUIZ_WEAK_THRESHOLD = 0.60
QUIZ_MASTERED_THRESHOLD = 0.85

# 轻量级有界内存读缓存（以 db_path + 文件修改时间 + 写版本号为键，任何写入自动失效）
_READ_CACHE: OrderedDict[tuple[Any, ...], Any] = OrderedDict()
_READ_CACHE_MAX = 128
_DATA_VERSION = 0


def get_db_cache_token_zyh(db_path: str) -> tuple[str, int, int]:
    """生成数据库缓存签名（路径 + 文件修改纳秒时间戳 + 内存写版本号）。"""
    try:
        mtime_ns = os.stat(db_path).st_mtime_ns if os.path.exists(db_path) else 0
    except OSError:
        mtime_ns = 0
    return (os.path.abspath(db_path), mtime_ns, _DATA_VERSION)


def bump_data_cache_zyh() -> int:
    """在发生写库/删库/重排操作后递增数据版本号并清空读缓存，确保前端立即可见最新结果。"""
    global _DATA_VERSION
    _DATA_VERSION += 1
    _READ_CACHE.clear()
    return _DATA_VERSION


def get_cached_value_zyh(cache_key: tuple[Any, ...]) -> tuple[bool, Any]:
    """从有界 LRU 读缓存获取结果并深拷贝外层字典列表，防止调用方修改污染缓存。"""
    if cache_key not in _READ_CACHE:
        return False, None
    _READ_CACHE.move_to_end(cache_key)
    val = _READ_CACHE[cache_key]
    if isinstance(val, list):
        return True, [dict(item) if isinstance(item, dict) else item for item in val]
    if isinstance(val, dict):
        return True, dict(val)
    if isinstance(val, tuple):
        return True, (list(val[0]), val[1]) if val and isinstance(val[0], list) else val
    return True, val


def set_cached_value_zyh(cache_key: tuple[Any, ...], value: Any) -> None:
    """写入有界 LRU 读缓存，超出容量时自动淘汰最久未用项。"""
    if isinstance(value, list):
        stored: Any = [dict(item) if isinstance(item, dict) else item for item in value]
    elif isinstance(value, dict):
        stored = dict(value)
    elif isinstance(value, tuple) and value and isinstance(value[0], list):
        stored = (list(value[0]), value[1])
    else:
        stored = value
    _READ_CACHE[cache_key] = stored
    _READ_CACHE.move_to_end(cache_key)
    while len(_READ_CACHE) > _READ_CACHE_MAX:
        _READ_CACHE.popitem(last=False)


def ensure_backend_db_zyh(db_path: str = DEFAULT_DB_PATH) -> bool:
    """初始化后端 SQLite 数据库与演示种子数据，返回是否已就绪。"""
    try:
        from core.database import init_db_lz

        ok = bool(init_db_lz(db_path))
        if ok:
            bump_data_cache_zyh()
        return ok
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("初始化后端数据库失败: %s", exc)
        return False


def load_subjects_zyh(db_path: str = DEFAULT_DB_PATH) -> tuple[list[str], bool]:
    """加载学科列表及数据库连接状态（带 mtime 缓存），返回 (subjects, is_db_connected)。"""
    ckey = ("subjects", get_db_cache_token_zyh(db_path))
    hit, cached = get_cached_value_zyh(ckey)
    if hit:
        return cached
    try:
        from core.database import get_knowledge_nodes_lz

        nodes = get_knowledge_nodes_lz(db_path=db_path)
        subjects: list[str] = []
        for node in nodes:
            subj = str(node.get("subject", "")).strip()
            if subj and subj not in subjects:
                subjects.append(subj)
        if subjects:
            res = (subjects, True)
            set_cached_value_zyh(ckey, res)
            return res
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("读取学科列表失败，降级使用演示学科: %s", exc)
    return get_demo_subjects_zyh(), False


def load_nodes_zyh(subject: str, db_path: str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """加载指定学科的知识点图谱列表（带 mtime 缓存），异常时降级到 Mock 数据。"""
    ckey = ("nodes", subject, get_db_cache_token_zyh(db_path))
    hit, cached = get_cached_value_zyh(ckey)
    if hit:
        return cached
    try:
        from core.database import get_knowledge_nodes_lz

        rows = get_knowledge_nodes_lz(subject=subject, db_path=db_path)
        if rows:
            set_cached_value_zyh(ckey, rows)
            return rows
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("读取知识点列表失败 (%s): %s", subject, exc)
    return get_mock_nodes_zyh(subject)


def load_resources_zyh(
    subject: str = "",
    status: str = "",
    keyword: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """从后端数据库加载多源学习资源（带 mtime 缓存），失败或未初始化时降级到 Mock 数据。"""
    ckey = ("resources", subject, status, keyword, get_db_cache_token_zyh(db_path))
    hit, cached = get_cached_value_zyh(ckey)
    if hit:
        return cached
    try:
        from core.database import get_resources_lz

        rows = get_resources_lz(subject=subject, status=status, keyword=keyword, db_path=db_path)
        if rows or subject or status or keyword or os.path.exists(db_path):
            set_cached_value_zyh(ckey, rows)
            return rows
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("读取学习资源失败: %s", exc)
    return get_mock_resources_zyh(subject=subject, status=status, keyword=keyword)


def persist_resource_note_zyh(
    resource_id: int,
    status: str,
    notes: str,
    db_path: str = DEFAULT_DB_PATH,
) -> bool:
    """将资源的学习状态与个人笔记持久化保存到 SQLite 并刷新读缓存。"""
    try:
        from core.database import update_resource_note_lz

        ok = bool(update_resource_note_lz(int(resource_id), status, notes, db_path=db_path))
        if ok:
            bump_data_cache_zyh()
        return ok
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("保存资源笔记失败 (id=%s): %s", resource_id, exc)
        return False


def assign_resource_subject_zyh(
    resource_id: int,
    target_subject: str,
    db_path: str = DEFAULT_DB_PATH,
) -> bool:
    """将跨学科搜索入库的资源归类到指定学科，使其纳入该学科列表与 M2 智能推荐。"""
    subj = target_subject.strip() if isinstance(target_subject, str) else ""
    if not subj or not isinstance(resource_id, int) or resource_id <= 0:
        return False
    try:
        with closing(sqlite3.connect(db_path, timeout=5)) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                cur = conn.execute(
                    "UPDATE resources SET subject=? WHERE id=?",
                    (subj, resource_id),
                )
            ok = cur.rowcount > 0
            if ok:
                bump_data_cache_zyh()
            return ok
    except (sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("资源归类学科失败 (id=%s -> %s): %s", resource_id, subj, exc)
        return False


def delete_resource_zyh(resource_id: int, db_path: str = DEFAULT_DB_PATH) -> bool:
    """按 ID 删除指定学习资源记录，返回是否删除成功。"""
    if not isinstance(resource_id, int) or resource_id <= 0:
        return False
    try:
        with closing(sqlite3.connect(db_path, timeout=5)) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                cur = conn.execute("DELETE FROM resources WHERE id=?", (resource_id,))
            ok = cur.rowcount > 0
            if ok:
                bump_data_cache_zyh()
            return ok
    except (sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("删除资源失败 (id=%s): %s", resource_id, exc)
        return False


def delete_subject_zyh(subject: str, db_path: str = DEFAULT_DB_PATH) -> bool:
    """在单事务内级联删除指定学科的测验记录、日程任务与知识点（保护外键约束）。"""
    subj = subject.strip() if isinstance(subject, str) else ""
    if not subj:
        return False
    try:
        with closing(sqlite3.connect(db_path, timeout=5)) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                node_ids = [
                    row[0]
                    for row in conn.execute(
                        "SELECT id FROM knowledge_nodes WHERE subject=?", (subj,)
                    ).fetchall()
                ]
                if not node_ids:
                    return False
                placeholders = ",".join("?" for _ in node_ids)
                conn.execute(
                    f"DELETE FROM quiz_records WHERE node_id IN ({placeholders})",
                    node_ids,
                )
                conn.execute("DELETE FROM daily_tasks WHERE subject=?", (subj,))
                cur = conn.execute("DELETE FROM knowledge_nodes WHERE subject=?", (subj,))
            ok = cur.rowcount > 0
            if ok:
                bump_data_cache_zyh()
            return ok
    except (sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("删除学科失败 (%s): %s", subj, exc)
        return False


def reset_demo_database_zyh(db_path: str = DEFAULT_DB_PATH) -> bool:
    """重建干净的本地演示 SQLite 数据库，使全部演示日期重新对齐到今天。"""
    try:
        for suffix in ("", "-journal", "-wal", "-shm"):
            target = f"{db_path}{suffix}"
            if os.path.exists(target):
                os.remove(target)
        bump_data_cache_zyh()
        return ensure_backend_db_zyh(db_path)
    except OSError as exc:
        LOGGER.warning("重置演示数据库失败: %s", exc)
        return False


def load_quiz_history_zyh(
    subject: str = "", db_path: str = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:
    """查询指定学科的历史测验与错题记录（带 mtime 缓存）。"""
    ckey = ("quiz_history", subject, get_db_cache_token_zyh(db_path))
    hit, cached = get_cached_value_zyh(ckey)
    if hit:
        return cached
    try:
        from core.database import get_quiz_history_lz

        rows = get_quiz_history_lz(subject=subject, db_path=db_path)
        if rows or os.path.exists(db_path):
            set_cached_value_zyh(ckey, rows)
            return rows
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("查询测验历史失败 (%s): %s", subject, exc)
    return get_mock_quiz_history_zyh(subject)


def persist_quiz_attempt_zyh(
    node_id: int,
    score_rate: float,
    total_q: int,
    correct_q: int,
    wrong_details: list[dict[str, Any]],
    db_path: str = DEFAULT_DB_PATH,
) -> int:
    """将前端一次在线自测结果写入 quiz_records 表，失败返回 0。"""
    try:
        from core.database import save_quiz_record_lz

        rec_id = int(
            save_quiz_record_lz(
                int(node_id),
                float(score_rate),
                int(total_q),
                int(correct_q),
                wrong_details,
                db_path=db_path,
            )
        )
        if rec_id > 0:
            bump_data_cache_zyh()
        return rec_id
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("保存测验记录失败 (node_id=%s): %s", node_id, exc)
        return 0


def load_tasks_zyh(
    subject: str, daily_hours: float = 2.0, db_path: str = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:
    """加载指定学科动态学习日程（带 mtime 缓存）：优先 core.planner，其次只读 SQLite，最后 Mock 兜底。"""
    ckey = ("tasks", subject, get_db_cache_token_zyh(db_path))
    hit, cached = get_cached_value_zyh(ckey)
    if hit:
        return cached
    try:
        from core.planner import get_study_plan_lz

        rows = get_study_plan_lz(subject, db_path=db_path)
        if rows or os.path.exists(db_path):
            set_cached_value_zyh(ckey, rows)
            return rows
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("调用 core.planner.get_study_plan_lz 失败: %s", exc)

    try:
        if os.path.exists(db_path):
            with closing(sqlite3.connect(db_path, timeout=5)) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT * FROM daily_tasks WHERE subject=? ORDER BY plan_date ASC, priority ASC, id ASC",
                    (subject,),
                ).fetchall()
                if rows:
                    res = [dict(r) for r in rows]
                    set_cached_value_zyh(ckey, res)
                    return res
    except (sqlite3.Error, OSError) as exc:
        LOGGER.warning("只读查询 daily_tasks 失败: %s", exc)

    return get_mock_plan_zyh(subject, daily_hours)


def save_generated_roadmap_zyh(
    subject: str, nodes: list[dict[str, Any]], db_path: str = DEFAULT_DB_PATH
) -> list[int]:
    """将 AI 或离线生成的计算机学科知识点路线持久化写入 SQLite。"""
    try:
        from core.database import init_db_lz, save_knowledge_nodes_lz

        init_db_lz(db_path)
        ids = save_knowledge_nodes_lz(subject, nodes, db_path=db_path)
        if ids:
            bump_data_cache_zyh()
        return ids
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("写入生成路线失败 (%s): %s", subject, exc)
        return []


def add_local_resource_zyh(resource: dict[str, Any], db_path: str = DEFAULT_DB_PATH) -> int:
    """将用户导入的本地学习笔记或收藏网页写入 resources 表。"""
    try:
        from core.database import init_db_lz, save_resources_lz

        init_db_lz(db_path)
        cnt = int(save_resources_lz([resource], db_path=db_path))
        if cnt > 0:
            bump_data_cache_zyh()
        return cnt
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("导入本地资源失败: %s", exc)
        return 0


def search_resources_bridge_zyh(
    keyword: str,
    subject: str = "",
    limit: int = 15,
    prefer_live: bool = True,
    db_path: str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """聚合检索学习资源：优先调用李政 M2 fetcher，支持任意计算机主题实时抓取与缓存兜底。"""
    kw = keyword.strip() if isinstance(keyword, str) else ""
    if kw:
        try:
            from core.fetcher import search_all_resources_lz

            result = search_all_resources_lz(
                keyword=kw, limit=limit, prefer_live=prefer_live, db_path=db_path, subject=subject
            )
            if prefer_live:
                bump_data_cache_zyh()
            if isinstance(result, dict) and "items" in result:
                return result
        except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
            LOGGER.warning("聚合检索调用失败，降级本地查询: %s", exc)

    items = load_resources_zyh(subject=subject, keyword=kw, db_path=db_path)
    return {
        "ok": bool(items),
        "source_mode": "cache",
        "message": "当前展示本地 SQLite 精选资源库",
        "items": items[:limit],
    }


def load_recommended_resources_zyh(
    node_id: int, top_k: int = 4, db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any]:
    """调用 M2 学情驱动推荐算法（带 mtime 缓存），按知识点薄弱/精通状态返回定制资源。"""
    ckey = ("recommend", int(node_id), int(top_k), get_db_cache_token_zyh(db_path))
    hit, cached = get_cached_value_zyh(ckey)
    if hit:
        return cached
    try:
        from core.fetcher import recommend_resources_lz

        res = recommend_resources_lz(int(node_id), top_k=int(top_k), db_path=db_path)
        if isinstance(res, dict) and "items" in res:
            set_cached_value_zyh(ckey, res)
            return res
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("加载智能推荐失败 (node_id=%s): %s", node_id, exc)
    return {"strategy": "巩固提升推荐", "node_name": "", "items": []}


def apply_quiz_and_update_zyh(
    node_id: int,
    score_rate: float,
    total_q: int,
    correct_q: int,
    wrong_details: list[dict[str, Any]],
    db_path: str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """直连 M3 测验反馈事务接口：保存测验并原子更新 SM-2 参数与掌握状态。"""
    try:
        from core.forgetting import apply_quiz_feedback_lz

        res = apply_quiz_feedback_lz(
            int(node_id),
            float(score_rate),
            int(total_q),
            int(correct_q),
            wrong_details,
            db_path=db_path,
        )
        if res.get("after"):
            bump_data_cache_zyh()
        return res
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("调用 apply_quiz_feedback_lz 失败，尝试降级写入记录: %s", exc)
        rec_id = persist_quiz_attempt_zyh(node_id, score_rate, total_q, correct_q, wrong_details, db_path=db_path)
        return {
            "before": {},
            "after": {},
            "trigger_hint": f"已降级保存测验记录（ID={rec_id}），暂未更新 SM-2 参数",
        }


def load_retention_curve_zyh(
    ef: float,
    interval_days: int,
    days_ahead: int = 14,
    last_reviewed_at: str = "",
) -> list[dict[str, float]]:
    """直连 M3 遗忘曲线点位计算，并按距上次复习天数自动对齐今日(D+0)真实保留率。"""
    elapsed_days = 0
    if isinstance(last_reviewed_at, str) and last_reviewed_at.strip():
        try:
            reviewed_date = datetime.fromisoformat(last_reviewed_at.strip()).date()
            elapsed_days = max(0, (date.today() - reviewed_date).days)
        except ValueError:
            elapsed_days = 0

    total_span = elapsed_days + int(days_ahead)
    raw_pts: list[dict[str, float]] = []
    try:
        from core.forgetting import calc_retention_curve_lz

        raw_pts = calc_retention_curve_lz(float(ef), int(interval_days), total_span)
    except (ImportError, ValueError, TypeError) as exc:
        LOGGER.warning("调用 calc_retention_curve_lz 失败，降级本地计算: %s", exc)

    if not raw_pts:
        raw_pts = get_mock_retention_curve_zyh(float(ef), int(interval_days), total_span)

    sliced = raw_pts[elapsed_days : elapsed_days + int(days_ahead) + 1]
    return [
        {"day": idx, "retention": pt["retention"]}
        for idx, pt in enumerate(sliced)
    ]


def load_due_reviews_zyh(
    subject: str = "", today: str = "", db_path: str = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:
    """直连 M3 高危遗忘/到期复习筛选接口（带 mtime 缓存），返回按紧急度排序的知识点列表。"""
    today_key = today or date.today().isoformat()
    ckey = ("due_reviews", subject, today_key, get_db_cache_token_zyh(db_path))
    hit, cached = get_cached_value_zyh(ckey)
    if hit:
        return cached
    try:
        from core.forgetting import get_due_review_nodes_lz

        rows = get_due_review_nodes_lz(subject=subject, today=today, db_path=db_path)
        set_cached_value_zyh(ckey, rows)
        return rows
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("加载到期复习节点失败: %s", exc)
        return []


def generate_initial_plan_zyh(
    subject: str, daily_hours: float = 2.0, start_date: str = "", db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any]:
    """直连 M3 初始拓扑排程接口，为指定学科生成并写入学习日程。"""
    try:
        from core.planner import generate_study_plan_lz

        res = generate_study_plan_lz(subject, float(daily_hours), start_date=start_date, db_path=db_path)
        if res.get("ok"):
            bump_data_cache_zyh()
        return res
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("生成初始排程失败 (%s): %s", subject, exc)
        return {"ok": False, "summary": "初始排程模块暂不可用", "tasks": []}


def trigger_dynamic_replan_zyh(
    subject: str,
    daily_hours: float,
    trigger_reason: str = "manual",
    start_date: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """直连 M3 动态重排引擎（支持学霸加速、卡壳补弱与学时/逾期平滑重排）。"""
    try:
        from core.planner import replan_dynamic_lz

        res = replan_dynamic_lz(
            subject,
            float(daily_hours),
            trigger_reason=trigger_reason,
            start_date=start_date,
            db_path=db_path,
        )
        if res.get("ok"):
            bump_data_cache_zyh()
        return res
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("触发动态重排失败 (%s): %s", subject, exc)
        return {"ok": False, "adjustments": ["动态重排调用异常，原有日程已保留"], "tasks": []}


def toggle_task_done_zyh(
    task_id: int,
    completed: bool,
    db_path: str = DEFAULT_DB_PATH,
    node_id: int | None = None,
) -> bool:
    """直连 M3 任务打卡持久化接口，完成新学任务时自动将未开始节点推进为学习中。"""
    try:
        from core.planner import mark_task_done_lz

        ok = bool(mark_task_done_lz(int(task_id), bool(completed), db_path=db_path))
        if ok and completed and isinstance(node_id, int) and node_id > 0:
            try:
                with closing(sqlite3.connect(db_path, timeout=5)) as conn:
                    with conn:
                        conn.execute(
                            "UPDATE knowledge_nodes SET status='learning' WHERE id=? AND status='pending'",
                            (node_id,),
                        )
            except sqlite3.Error as exc:
                LOGGER.warning("打卡联动更新节点状态失败 (node_id=%s): %s", node_id, exc)
        if ok:
            bump_data_cache_zyh()
        return ok
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("任务打卡持久化失败 (task_id=%s): %s", task_id, exc)
        return False


def has_prereq_cycle_zyh(
    nodes: list[dict[str, Any]],
    target_name: str,
    new_prereqs: list[str],
    old_name: str = "",
) -> bool:
    """检测在新增或修改节点前置依赖后，当前学科知识图谱是否存在循环依赖。"""
    clean_target = str(target_name or "").strip()
    clean_old = str(old_name or "").strip()
    if not clean_target:
        return False
    if clean_target in new_prereqs:
        return True

    adj: dict[str, list[str]] = {}
    for n in nodes:
        n_name = str(n.get("name", "")).strip()
        if not n_name:
            continue
        mapped_name = clean_target if (clean_old and n_name == clean_old) else n_name
        raw_pres = [str(p).strip() for p in (n.get("prerequisites") or []) if str(p).strip()]
        if clean_old and clean_old != clean_target:
            raw_pres = [clean_target if p == clean_old else p for p in raw_pres]
        adj[mapped_name] = raw_pres

    adj[clean_target] = [str(p).strip() for p in new_prereqs if str(p).strip()]

    state: dict[str, int] = {}

    def dfs_cycle_zyh(node_key: str) -> bool:
        """深度优先遍历依赖有向边，发现灰节点即判定存在环。"""
        cur_state = state.get(node_key, 0)
        if cur_state == 1:
            return True
        if cur_state == 2:
            return False
        state[node_key] = 1
        for dep in adj.get(node_key, ()):
            if dep in adj and dfs_cycle_zyh(dep):
                return True
        state[node_key] = 2
        return False

    return any(dfs_cycle_zyh(k) for k in adj)


def upsert_knowledge_node_zyh(
    subject: str,
    name: str,
    description: str,
    prerequisites: list[str],
    estimated_hours: float,
    difficulty: int,
    node_id: int | None = None,
    db_path: str = DEFAULT_DB_PATH,
) -> tuple[bool, str]:
    """新增或编辑单个知识点节点，校验重名与循环依赖并同步更新引用关系。"""
    subj = str(subject or "").strip()
    clean_name = str(name or "").strip()
    clean_desc = str(description or "").strip() or f"{subj}：掌握{clean_name}的核心原理与实践"
    if not subj or not clean_name:
        return False, "学科与知识点名称不能为空。"
    try:
        hours_val = round(float(estimated_hours), 2)
        diff_val = int(difficulty)
    except (TypeError, ValueError):
        return False, "预估学时或难度格式不合法。"
    if not (0.5 <= hours_val <= 20.0):
        return False, "预估学时需在 0.5 ~ 20.0 小时之间。"
    if not (1 <= diff_val <= 5):
        return False, "难度等级需在 1 ~ 5 之间。"

    try:
        from core.database import get_knowledge_nodes_lz, init_db_lz, save_knowledge_nodes_lz

        init_db_lz(db_path)
        existing_nodes = get_knowledge_nodes_lz(subject=subj, db_path=db_path)
        old_name = ""
        if node_id is not None:
            target_row = next((n for n in existing_nodes if n.get("id") == int(node_id)), None)
            if target_row is None:
                return False, "未找到待编辑的知识点，可能已被删除。"
            old_name = str(target_row.get("name", "")).strip()

        for n in existing_nodes:
            n_name = str(n.get("name", "")).strip()
            if n_name == clean_name and (node_id is None or n.get("id") != int(node_id)):
                return False, f"当前学科已存在同名知识点「{clean_name}」。"

        valid_names = {str(n.get("name", "")).strip() for n in existing_nodes}
        raw_prereqs = [str(p).strip() for p in (prerequisites or []) if str(p).strip()]
        if clean_name in raw_prereqs or (old_name and old_name in raw_prereqs):
            return False, "知识点不能将自身设为前置依赖。"
        clean_prereqs: list[str] = []
        for p in raw_prereqs:
            if p in valid_names and p not in clean_prereqs:
                clean_prereqs.append(p)

        if has_prereq_cycle_zyh(existing_nodes, clean_name, clean_prereqs, old_name=old_name):
            return False, "前置依赖存在循环依赖，请调整后再保存。"

        if node_id is None:
            ids = save_knowledge_nodes_lz(
                subj,
                [
                    {
                        "name": clean_name,
                        "description": clean_desc,
                        "prerequisites": clean_prereqs,
                        "estimated_hours": hours_val,
                        "difficulty": diff_val,
                        "status": "pending",
                    }
                ],
                db_path=db_path,
            )
            if ids:
                bump_data_cache_zyh()
                return True, f"已新增知识点「{clean_name}」。"
            return False, "新增知识点失败，请检查输入数据。"

        with closing(sqlite3.connect(db_path, timeout=5)) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                cur = conn.execute(
                    "UPDATE knowledge_nodes SET name=?, description=?, prerequisites=?, estimated_hours=?, difficulty=? "
                    "WHERE id=? AND subject=?",
                    (
                        clean_name,
                        clean_desc,
                        json.dumps(clean_prereqs, ensure_ascii=False),
                        hours_val,
                        diff_val,
                        int(node_id),
                        subj,
                    ),
                )
                if cur.rowcount <= 0:
                    return False, "未找到待更新的知识点。"
                if old_name and old_name != clean_name:
                    conn.execute(
                        "UPDATE daily_tasks SET node_name=? WHERE node_id=?",
                        (clean_name, int(node_id)),
                    )
                    siblings = conn.execute(
                        "SELECT id, prerequisites FROM knowledge_nodes WHERE subject=? AND id!=?",
                        (subj, int(node_id)),
                    ).fetchall()
                    for sib_id, raw_pre_json in siblings:
                        try:
                            pre_list = json.loads(raw_pre_json or "[]")
                        except ValueError:
                            pre_list = []
                        if isinstance(pre_list, list) and old_name in pre_list:
                            updated_pres = [clean_name if p == old_name else p for p in pre_list]
                            conn.execute(
                                "UPDATE knowledge_nodes SET prerequisites=? WHERE id=?",
                                (json.dumps(updated_pres, ensure_ascii=False), sib_id),
                            )
        bump_data_cache_zyh()
        return True, f"已更新知识点「{clean_name}」。"
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("保存知识点失败 (%s/%s): %s", subj, clean_name, exc)
        return False, f"保存知识点失败：{exc}"


def delete_knowledge_node_zyh(
    node_id: int, subject: str, db_path: str = DEFAULT_DB_PATH
) -> tuple[bool, str]:
    """在单事务内级联删除单个知识点，并自动清理其余节点的前置依赖引用。"""
    subj = str(subject or "").strip()
    if not subj or not isinstance(node_id, int) or node_id <= 0:
        return False, "待删除的知识点参数无效。"
    try:
        with closing(sqlite3.connect(db_path, timeout=5)) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                rows = conn.execute(
                    "SELECT id, name, prerequisites FROM knowledge_nodes WHERE subject=?",
                    (subj,),
                ).fetchall()
                if len(rows) <= 1:
                    return False, "每个学科至少保留 1 个知识点；如需移除整门学科请使用「删除学科」。"
                target = next((r for r in rows if r[0] == node_id), None)
                if target is None:
                    return False, "未找到该知识点，可能已被删除。"
                target_name = str(target[1])

                for sib_id, _, raw_pre_json in rows:
                    if sib_id == node_id:
                        continue
                    try:
                        pre_list = json.loads(raw_pre_json or "[]")
                    except ValueError:
                        pre_list = []
                    if isinstance(pre_list, list) and target_name in pre_list:
                        cleaned_pres = [p for p in pre_list if p != target_name]
                        conn.execute(
                            "UPDATE knowledge_nodes SET prerequisites=? WHERE id=?",
                            (json.dumps(cleaned_pres, ensure_ascii=False), sib_id),
                        )

                conn.execute("DELETE FROM quiz_records WHERE node_id=?", (node_id,))
                conn.execute("DELETE FROM daily_tasks WHERE node_id=?", (node_id,))
                cur = conn.execute(
                    "DELETE FROM knowledge_nodes WHERE id=? AND subject=?",
                    (node_id, subj),
                )
            if cur.rowcount > 0:
                bump_data_cache_zyh()
                return True, f"已删除知识点「{target_name}」。"
            return False, "删除知识点失败。"
    except (sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("删除知识点失败 (id=%s): %s", node_id, exc)
        return False, f"删除知识点失败：{exc}"


def load_global_due_reviews_zyh(db_path: str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """跨学科聚合全站高危遗忘与到期复习知识点，按当前记忆保留率升序排列。"""
    ckey = ("global_due", date.today().isoformat(), get_db_cache_token_zyh(db_path))
    hit, cached = get_cached_value_zyh(ckey)
    if hit:
        return cached
    subjects, connected = load_subjects_zyh(db_path=db_path)
    if not connected:
        return []
    merged: list[dict[str, Any]] = []
    for subj in subjects:
        due_rows = load_due_reviews_zyh(subj, db_path=db_path)
        for item in due_rows:
            copy_item = dict(item)
            copy_item["subject"] = subj
            merged.append(copy_item)
    merged.sort(
        key=lambda x: (
            float(x.get("current_retention", 100.0)),
            str(x.get("next_review_date") or "9999-12-31"),
        )
    )
    set_cached_value_zyh(ckey, merged)
    return merged


def export_database_backup_json_zyh(db_path: str = DEFAULT_DB_PATH) -> bytes:
    """导出 SQLite 全部学习数据表为带版本标识的 UTF-8 JSON 备份字节流。"""
    tables_data: dict[str, list[dict[str, Any]]] = {
        "resources": [],
        "knowledge_nodes": [],
        "daily_tasks": [],
        "quiz_records": [],
    }
    if os.path.exists(db_path):
        try:
            with closing(sqlite3.connect(db_path, timeout=5)) as conn:
                conn.row_factory = sqlite3.Row
                for tbl in tables_data:
                    rows = conn.execute(f"SELECT * FROM {tbl} ORDER BY id ASC").fetchall()
                    tables_data[tbl] = [dict(r) for r in rows]
        except (sqlite3.Error, OSError) as exc:
            LOGGER.warning("导出全量 JSON 备份失败: %s", exc)
    payload = {
        "app": "CS-Planner",
        "schema_version": 1,
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "tables": tables_data,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def import_database_backup_json_zyh(
    raw_bytes: bytes, db_path: str = DEFAULT_DB_PATH
) -> tuple[bool, str]:
    """校验并原子恢复全量 JSON 备份文件到 SQLite（失败自动回滚，不破坏现有数据）。"""
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
        return False, "备份文件不是合法的 UTF-8 JSON。"

    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        return False, "备份文件缺少有效的 schema_version（仅支持版本 1）。"
    tables = payload.get("tables")
    required_tables = ("resources", "knowledge_nodes", "daily_tasks", "quiz_records")
    if not isinstance(tables, dict) or not all(
        isinstance(tables.get(t), list) and all(isinstance(r, dict) for r in tables[t])
        for t in required_tables
    ):
        return False, "备份文件表结构不完整，请确认由本系统导出。"
    if len(tables["knowledge_nodes"]) < 1:
        return False, "备份文件中至少需包含 1 个知识点，已取消导入。"

    table_cols: dict[str, tuple[str, ...]] = {
        "resources": (
            "id", "title", "url", "source", "subject", "description",
            "stars", "language", "difficulty", "tags", "quality_score",
            "status", "notes", "updated_at",
        ),
        "knowledge_nodes": (
            "id", "subject", "name", "description", "prerequisites",
            "estimated_hours", "difficulty", "status", "ef",
            "interval_days", "repetitions", "last_score",
            "last_reviewed_at", "next_review_date",
        ),
        "daily_tasks": (
            "id", "subject", "node_id", "node_name", "plan_date",
            "task_type", "allocated_hours", "priority", "completed", "reason",
        ),
        "quiz_records": (
            "id", "node_id", "score_rate", "total_questions",
            "correct_count", "wrong_details", "created_at",
        ),
    }
    json_cols = {"tags", "prerequisites", "wrong_details"}

    try:
        from core.database import init_db_lz

        init_db_lz(db_path)
        with closing(sqlite3.connect(db_path, timeout=5)) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                for del_tbl in ("quiz_records", "daily_tasks", "knowledge_nodes", "resources"):
                    conn.execute(f"DELETE FROM {del_tbl}")
                for ins_tbl in ("resources", "knowledge_nodes", "daily_tasks", "quiz_records"):
                    cols = table_cols[ins_tbl]
                    placeholders = ",".join("?" for _ in cols)
                    sql = f"INSERT INTO {ins_tbl} ({','.join(cols)}) VALUES ({placeholders})"
                    for row in tables[ins_tbl]:
                        vals = []
                        for c in cols:
                            v = row.get(c)
                            if c in json_cols and isinstance(v, (list, dict)):
                                v = json.dumps(v, ensure_ascii=False)
                            vals.append(v)
                        conn.execute(sql, vals)
        bump_data_cache_zyh()
        return (
            True,
            f"已恢复 {len(tables['resources'])} 条资源、{len(tables['knowledge_nodes'])} 个知识点、"
            f"{len(tables['daily_tasks'])} 条日程与 {len(tables['quiz_records'])} 条测验记录。",
        )
    except (ImportError, sqlite3.Error, OSError, ValueError, TypeError) as exc:
        LOGGER.warning("导入 JSON 备份失败，已自动回滚: %s", exc)
        return False, f"备份导入失败（已保持原数据不变）：{exc}"
