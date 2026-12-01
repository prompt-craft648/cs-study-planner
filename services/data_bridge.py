# -*- coding: utf-8 -*-
"""
前后端数据桥接层（赵殷昊维护）。
统一封装对李政 core/ 模块的调用；当某些后端阶段模块尚未交付或发生异常时，
优雅降级至 SQLite 只读兜底或 services/mock_provider.py 模拟数据。
所有自定义函数严格以 _zyh 结尾。
"""

from contextlib import closing
import os
import sqlite3
from typing import Any

from services.mock_provider import (
    get_demo_subjects_zyh,
    get_mock_nodes_zyh,
    get_mock_plan_zyh,
    get_mock_quiz_history_zyh,
    get_mock_resources_zyh,
)

DEFAULT_DB_PATH = "data/study_planner.db"


def ensure_backend_db_zyh(db_path: str = DEFAULT_DB_PATH) -> bool:
    """初始化后端 SQLite 数据库与演示种子数据，返回是否已就绪。"""
    try:
        from core.database import init_db_lz

        return bool(init_db_lz(db_path))
    except Exception:
        return False


def load_subjects_zyh(db_path: str = DEFAULT_DB_PATH) -> tuple[list[str], bool]:
    """加载学科列表及数据库连接状态，返回 (subjects, is_db_connected)。"""
    try:
        from core.database import get_knowledge_nodes_lz

        nodes = get_knowledge_nodes_lz(db_path=db_path)
        subjects: list[str] = []
        for node in nodes:
            subj = str(node.get("subject", "")).strip()
            if subj and subj not in subjects:
                subjects.append(subj)
        if subjects:
            return subjects, True
    except Exception:
        pass
    return get_demo_subjects_zyh(), False


def load_nodes_zyh(subject: str, db_path: str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """加载指定学科的知识点图谱列表，异常时降级到 Mock 数据。"""
    try:
        from core.database import get_knowledge_nodes_lz

        rows = get_knowledge_nodes_lz(subject=subject, db_path=db_path)
        if rows:
            return rows
    except Exception:
        pass
    return get_mock_nodes_zyh(subject)


def load_resources_zyh(
    subject: str = "",
    status: str = "",
    keyword: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """从后端数据库加载多源学习资源，失败或未初始化时降级到 Mock 数据。"""
    try:
        from core.database import get_resources_lz

        rows = get_resources_lz(subject=subject, status=status, keyword=keyword, db_path=db_path)
        if rows or subject or status or keyword:
            return rows
    except Exception:
        pass
    return get_mock_resources_zyh(subject=subject, status=status, keyword=keyword)


def persist_resource_note_zyh(
    resource_id: int,
    status: str,
    notes: str,
    db_path: str = DEFAULT_DB_PATH,
) -> bool:
    """将资源的学习状态与个人笔记持久化保存到 SQLite。"""
    try:
        from core.database import update_resource_note_lz

        return bool(update_resource_note_lz(int(resource_id), status, notes, db_path=db_path))
    except Exception:
        return False


def load_quiz_history_zyh(
    subject: str = "", db_path: str = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:
    """查询指定学科的历史测验与错题记录。"""
    try:
        from core.database import get_quiz_history_lz

        rows = get_quiz_history_lz(subject=subject, db_path=db_path)
        if rows or ensure_backend_db_zyh(db_path):
            return rows
    except Exception:
        pass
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

        return int(
            save_quiz_record_lz(
                int(node_id),
                float(score_rate),
                int(total_q),
                int(correct_q),
                wrong_details,
                db_path=db_path,
            )
        )
    except Exception:
        return 0


def load_tasks_zyh(
    subject: str, daily_hours: float = 2.0, db_path: str = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:
    """加载指定学科动态学习日程：优先 core.planner，其次只读 SQLite，最后 Mock 兜底。"""
    try:
        from core.planner import get_study_plan_lz

        rows = get_study_plan_lz(subject, db_path=db_path)
        if rows:
            return rows
    except Exception:
        pass

    try:
        if os.path.exists(db_path):
            with closing(sqlite3.connect(db_path, timeout=5)) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT * FROM daily_tasks WHERE subject=? ORDER BY plan_date ASC, priority ASC, id ASC",
                    (subject,),
                ).fetchall()
                if rows:
                    return [dict(r) for r in rows]
    except Exception:
        pass

    return get_mock_plan_zyh(subject, daily_hours)


def save_generated_roadmap_zyh(
    subject: str, nodes: list[dict[str, Any]], db_path: str = DEFAULT_DB_PATH
) -> list[int]:
    """将 AI 或离线生成的计算机学科知识点路线持久化写入 SQLite。"""
    try:
        from core.database import init_db_lz, save_knowledge_nodes_lz

        init_db_lz(db_path)
        return save_knowledge_nodes_lz(subject, nodes, db_path=db_path)
    except Exception:
        return []


def add_local_resource_zyh(resource: dict[str, Any], db_path: str = DEFAULT_DB_PATH) -> int:
    """将用户导入的本地学习笔记或收藏网页写入 resources 表。"""
    try:
        from core.database import init_db_lz, save_resources_lz

        init_db_lz(db_path)
        return int(save_resources_lz([resource], db_path=db_path))
    except Exception:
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
                keyword=kw, limit=limit, prefer_live=prefer_live, db_path=db_path
            )
            if isinstance(result, dict) and "items" in result:
                return result
        except Exception:
            pass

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
    """调用 M2 学情驱动推荐算法，按知识点薄弱/精通状态返回定制资源。"""
    try:
        from core.fetcher import recommend_resources_lz

        res = recommend_resources_lz(int(node_id), top_k=int(top_k), db_path=db_path)
        if isinstance(res, dict) and "items" in res:
            return res
    except Exception:
        pass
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

        return apply_quiz_feedback_lz(
            int(node_id),
            float(score_rate),
            int(total_q),
            int(correct_q),
            wrong_details,
            db_path=db_path,
        )
    except Exception:
        rec_id = persist_quiz_attempt_zyh(node_id, score_rate, total_q, correct_q, wrong_details, db_path=db_path)
        return {
            "before": {},
            "after": {},
            "trigger_hint": f"已降级保存测验记录（ID={rec_id}），暂未更新 SM-2 参数",
        }


def load_retention_curve_zyh(
    ef: float, interval_days: int, days_ahead: int = 14
) -> list[dict[str, float]]:
    """直连 M3 遗忘曲线点位计算函数，异常时降级至本地模拟曲线。"""
    try:
        from core.forgetting import calc_retention_curve_lz

        pts = calc_retention_curve_lz(float(ef), int(interval_days), int(days_ahead))
        if pts:
            return pts
    except Exception:
        pass
    from services.mock_provider import get_mock_retention_curve_zyh

    return get_mock_retention_curve_zyh(float(ef), int(interval_days), int(days_ahead))


def load_due_reviews_zyh(
    subject: str = "", today: str = "", db_path: str = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:
    """直连 M3 高危遗忘/到期复习筛选接口，返回按紧急度排序的知识点列表。"""
    try:
        from core.forgetting import get_due_review_nodes_lz

        return get_due_review_nodes_lz(subject=subject, today=today, db_path=db_path)
    except Exception:
        return []


def generate_initial_plan_zyh(
    subject: str, daily_hours: float = 2.0, start_date: str = "", db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any]:
    """直连 M3 初始拓扑排程接口，为指定学科生成并写入学习日程。"""
    try:
        from core.planner import generate_study_plan_lz

        return generate_study_plan_lz(subject, float(daily_hours), start_date=start_date, db_path=db_path)
    except Exception:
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

        return replan_dynamic_lz(
            subject,
            float(daily_hours),
            trigger_reason=trigger_reason,
            start_date=start_date,
            db_path=db_path,
        )
    except Exception:
        return {"ok": False, "adjustments": ["动态重排调用异常，原有日程已保留"], "tasks": []}


def toggle_task_done_zyh(
    task_id: int, completed: bool, db_path: str = DEFAULT_DB_PATH
) -> bool:
    """直连 M3 任务打卡持久化接口，更新 daily_tasks.completed 字段。"""
    try:
        from core.planner import mark_task_done_lz

        return bool(mark_task_done_lz(int(task_id), bool(completed), db_path=db_path))
    except Exception:
        return False
