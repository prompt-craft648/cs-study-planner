# -*- coding: utf-8 -*-
r"""
阶段五全系统端到端集成测试、破坏性压测与红线巡检脚本（赵殷昊维护）。
覆盖 5 大验证：
1. 彻底断网 / API 超时降级兜底压测；
2. 无 API Key 离线运行压测；
3. 极端与非法输入容错压测（空值、乱码、SQL 注入字符、负数/超界数值）；
4. 删库冷启动 + 7 步全闭环 + Markdown/Word 报告导出校验；
5. 全项目 AST 红线巡检（_zyh / _lz 函数后缀、docstring 覆盖、无硬编码密钥）。

运行方式：.\.venv\Scripts\python.exe -X utf8 scripts/test_e2e_zyh.py
所有自定义函数严格以 _zyh 结尾。
"""

import ast
from datetime import date, timedelta
import io
import os
import pathlib
import py_compile
import re
import sys
import tempfile
from unittest.mock import patch

from docx import Document
import requests

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from services.ai_helper import (
    generate_learning_roadmap_zyh,
    generate_node_quiz_zyh,
    generate_readme_guide_zyh,
    test_ai_connection_zyh,
)
from services.data_bridge import (
    add_local_resource_zyh,
    apply_quiz_and_update_zyh,
    ensure_backend_db_zyh,
    generate_initial_plan_zyh,
    load_due_reviews_zyh,
    load_nodes_zyh,
    load_quiz_history_zyh,
    load_recommended_resources_zyh,
    load_resources_zyh,
    load_retention_curve_zyh,
    load_subjects_zyh,
    load_tasks_zyh,
    persist_resource_note_zyh,
    save_generated_roadmap_zyh,
    search_resources_bridge_zyh,
    toggle_task_done_zyh,
    trigger_dynamic_replan_zyh,
)
from services.exporter import build_docx_report_bytes_zyh, build_markdown_report_zyh
from ui.dashboard import (
    build_mastery_figure_zyh,
    build_quiz_trend_figure_zyh,
    build_retention_figure_zyh,
)
from ui.export_view import check_backend_ready_zyh


def test_offline_and_timeout_stress_zyh(tmp_db: str) -> None:
    """压测 1：模拟彻底断网与超时，验证检索缓存降级与 AI 离线兜底均不崩溃。"""
    with patch("requests.get", side_effect=requests.ConnectionError("模拟断网")), patch(
        "services.ai_helper.load_env_config_zyh",
        return_value={"AI_API_KEY": "", "AI_BASE_URL": "", "AI_MODEL": "", "GITHUB_TOKEN": ""},
    ):
        res_pack = search_resources_bridge_zyh("Python", prefer_live=True, db_path=tmp_db)
        assert res_pack["ok"] is True
        assert res_pack["source_mode"] == "cache"
        assert len(res_pack["items"]) >= 1

        guide = generate_readme_guide_zyh(
            {
                "title": "Python-100-Days",
                "url": "https://github.com/jackfrued/Python-100-Days",
                "description": "百天 Python 教程",
                "difficulty": "beginner",
                "language": "Python",
                "tags": ["tutorial"],
            },
            api_key="",
        )
        assert guide["ok"] is True and guide["mode"] == "offline" and len(guide["guide_md"]) > 40

        conn_check = test_ai_connection_zyh("", "https://open.bigmodel.cn/api/paas/v4/", "glm-4-flash")
        assert conn_check["ok"] is False

        rm = generate_learning_roadmap_zyh("计算机网络", "掌握 TCP/IP")
        assert rm["ok"] is True and rm["mode"] == "offline" and len(rm["nodes"]) == 6

        qz = generate_node_quiz_zyh("计算机网络", "TCP三次握手", "连接建立机制", num_questions=3)
        assert qz["ok"] is True and qz["mode"] == "offline" and len(qz["questions"]) == 3
        for q in qz["questions"]:
            assert len(q["options"]) == 4 and q["answer"] in q["options"]


def test_invalid_inputs_stress_zyh(tmp_db: str) -> None:
    """压测 2：空输入、乱码、SQL 注入字符、负数与越界数值容错测试。"""
    assert search_resources_bridge_zyh("", db_path=tmp_db)["items"] is not None
    sqli_res = search_resources_bridge_zyh("' OR 1=1 --", prefer_live=False, db_path=tmp_db)
    assert sqli_res["items"] == []

    # 非法学时重排应失败并保护原有日程
    before_tasks = load_tasks_zyh("Python核心", db_path=tmp_db)
    for bad_hours in (-5.0, 0.0, 9999.0):
        bad_replan = trigger_dynamic_replan_zyh("Python核心", bad_hours, db_path=tmp_db)
        assert bad_replan["ok"] is False
    assert load_tasks_zyh("Python核心", db_path=tmp_db) == before_tasks

    # 不存在节点与非法分数
    bad_fb = apply_quiz_and_update_zyh(-999, 0.5, 3, 1, [], db_path=tmp_db)
    assert not bad_fb.get("after")
    nodes = load_nodes_zyh("Python核心", db_path=tmp_db)
    bad_score_fb = apply_quiz_and_update_zyh(nodes[0]["id"], 1.5, 3, 3, [], db_path=tmp_db)
    assert not bad_score_fb.get("after")

    assert toggle_task_done_zyh(-1, True, db_path=tmp_db) is False
    assert persist_resource_note_zyh(-1, "done", "note", db_path=tmp_db) is False
    assert persist_resource_note_zyh(1, "invalid_status", "note", db_path=tmp_db) is False
    assert add_local_resource_zyh({"title": "", "url": ""}, db_path=tmp_db) == 0
    assert load_recommended_resources_zyh(-999, db_path=tmp_db)["items"] == []


def test_cold_start_full_loop_zyh(tmp_db: str) -> None:
    """压测 3：删库冷启动 -> 建路线 -> 排程 -> 低分补弱 -> 高分加速 -> 打卡 -> 导出 Word/MD。"""
    assert ensure_backend_db_zyh(tmp_db) is True
    subjects, connected = load_subjects_zyh(tmp_db)
    assert connected is True and subjects == ["Python核心", "数据结构", "MySQL"]

    # 无 Key 离线创建新学科路线并入库、排程
    with patch(
        "services.ai_helper.load_env_config_zyh",
        return_value={"AI_API_KEY": "", "AI_BASE_URL": "", "AI_MODEL": "", "GITHUB_TOKEN": ""},
    ):
        rm = generate_learning_roadmap_zyh("操作系统", "掌握进程调度与虚拟内存")
    saved_ids = save_generated_roadmap_zyh("操作系统", rm["nodes"], db_path=tmp_db)
    assert len(saved_ids) == 6
    init_plan = generate_initial_plan_zyh("操作系统", daily_hours=2.0, db_path=tmp_db)
    assert init_plan["ok"] is True and len(init_plan["tasks"]) >= 6

    # 低分刷题触发 SM-2 重置与次日卡壳补弱重排
    fb_low = apply_quiz_and_update_zyh(
        saved_ids[0],
        0.33,
        3,
        1,
        [{"question": "进程与线程区别", "your_answer": "A", "answer": "A", "correct_answer": "B", "explanation": "略"}],
        db_path=tmp_db,
    )
    assert fb_low["after"]["status"] == "weak" and fb_low["after"]["interval_days"] == 1
    replan_low = trigger_dynamic_replan_zyh("操作系统", 1.5, trigger_reason="quiz_low", db_path=tmp_db)
    assert replan_low["ok"] is True
    remedials = [t for t in replan_low["tasks"] if t["task_type"] == "remedial"]
    assert remedials and remedials[0]["plan_date"] == (date.today() + timedelta(days=1)).isoformat()

    # 连续两次高分触发学霸加速
    for _ in range(2):
        fb_high = apply_quiz_and_update_zyh(saved_ids[0], 0.95, 3, 3, [], db_path=tmp_db)
    assert fb_high["after"]["status"] == "mastered" and fb_high["after"]["interval_days"] == 6
    replan_fast = trigger_dynamic_replan_zyh("操作系统", 2.0, trigger_reason="quiz_high", db_path=tmp_db)
    assert replan_fast["ok"] is True
    assert not any(t["node_id"] == saved_ids[0] and t["task_type"] == "learn" for t in replan_fast["tasks"])

    # 打卡任务持久化 + 重排保留已完成任务
    first_tid = replan_fast["tasks"][0]["id"]
    assert toggle_task_done_zyh(first_tid, True, db_path=tmp_db) is True
    after_replan = trigger_dynamic_replan_zyh("操作系统", 1.0, trigger_reason="hours_changed", db_path=tmp_db)
    assert after_replan["ok"] is True
    all_os_tasks = load_tasks_zyh("操作系统", db_path=tmp_db)
    assert any(t["id"] == first_tid and t["completed"] == 1 for t in all_os_tasks)

    # 看板图表 + 推荐 + Markdown/Word 导出校验
    py_nodes = load_nodes_zyh("Python核心", db_path=tmp_db)
    py_tasks = load_tasks_zyh("Python核心", db_path=tmp_db)
    py_hist = load_quiz_history_zyh("Python核心", db_path=tmp_db)
    due = load_due_reviews_zyh("Python核心", db_path=tmp_db)
    assert len(due) >= 1
    curve = load_retention_curve_zyh(2.5, 6, 14)
    assert len(curve) == 15 and curve[0]["retention"] == 100
    build_retention_figure_zyh(py_nodes)
    build_mastery_figure_zyh(py_nodes)
    build_quiz_trend_figure_zyh(py_hist)

    weak_node = next(n for n in py_nodes if n["status"] == "weak")
    mastered_node = next(n for n in py_nodes if n["status"] == "mastered")
    assert load_recommended_resources_zyh(weak_node["id"], db_path=tmp_db)["strategy"] == "补弱入门推荐"
    assert load_recommended_resources_zyh(mastered_node["id"], db_path=tmp_db)["strategy"] == "进阶实战推荐"

    md_text = build_markdown_report_zyh("Python核心", py_nodes, py_tasks, py_hist, due_nodes=due)
    assert "Python核心" in md_text and "高危遗忘" in md_text
    docx_bytes = build_docx_report_bytes_zyh("Python核心", py_nodes, py_tasks, py_hist, due_nodes=due)
    parsed_doc = Document(io.BytesIO(docx_bytes))
    assert len(parsed_doc.paragraphs) >= 6 and len(parsed_doc.tables) == 2


def test_project_redlines_zyh() -> tuple[int, int]:
    """压测 4：全项目 AST 命名后缀、docstring、语法与无硬编码密钥红线巡检。"""
    zyh_files = (
        [ROOT_DIR / "app.py"]
        + sorted((ROOT_DIR / "services").glob("*.py"))
        + sorted((ROOT_DIR / "ui").glob("*.py"))
        + sorted((ROOT_DIR / "scripts").glob("*.py"))
    )
    lz_files = sorted((ROOT_DIR / "core").glob("*.py")) + sorted((ROOT_DIR / "tests").glob("*.py"))

    secret_pattern = re.compile(r"[0-9a-f]{32}\.[A-Za-z0-9]{10,}|sk-[A-Za-z0-9]{20,}")

    def audit_group_zyh(files: list[pathlib.Path], suffix: str) -> int:
        """校验指定分组内所有文件的编译、函数后缀、docstring 及无明文密钥。"""
        fn_count = 0
        for fp in files:
            py_compile.compile(str(fp), doraise=True)
            text = fp.read_text(encoding="utf-8")
            assert not secret_pattern.search(text), f"疑似发现硬编码密钥：{fp.relative_to(ROOT_DIR)}"
            tree = ast.parse(text, filename=str(fp))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fn_count += 1
                    name = node.name
                    if not (name.startswith("__") and name.endswith("__")):
                        assert name.endswith(suffix), f"函数缺少 {suffix} 后缀：{fp.relative_to(ROOT_DIR)}:{node.lineno} {name}"
                    assert ast.get_docstring(node), f"函数缺少 docstring：{fp.relative_to(ROOT_DIR)}:{node.lineno} {name}"
        return fn_count

    zyh_cnt = audit_group_zyh(zyh_files, "_zyh")
    lz_cnt = audit_group_zyh(lz_files, "_lz")
    bmap = check_backend_ready_zyh()
    assert all(bmap.values()), f"后端模块未全就绪：{bmap}"
    return zyh_cnt, lz_cnt


def main_zyh() -> None:
    """运行阶段五全部自动化压测与红线巡检。"""
    zyh_cnt, lz_cnt = test_project_redlines_zyh()
    with tempfile.TemporaryDirectory(prefix=".stage5-stress-", dir=ROOT_DIR) as tmpdir:
        tmp_db = os.path.join(tmpdir, "stress_test.db")
        test_cold_start_full_loop_zyh(tmp_db)
        test_offline_and_timeout_stress_zyh(tmp_db)
        test_invalid_inputs_stress_zyh(tmp_db)
    print(
        f"阶段五全量压测与红线巡检全部通过！\n"
        f"- 函数命名与注释全检：赵殷昊 {zyh_cnt} 个 (_zyh) + 李政 {lz_cnt} 个 (_lz)，共 {zyh_cnt + lz_cnt} 个，0 违规，0 硬编码密钥\n"
        f"- 压测覆盖：断网缓存降级、无 Key 离线兜底、SQL 注入与非法数值容错、删库冷启动全闭环、Word/Markdown 导出校验"
    )


if __name__ == "__main__":
    main_zyh()
