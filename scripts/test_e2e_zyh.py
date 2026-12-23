# -*- coding: utf-8 -*-
r"""
阶段五全系统端到端集成测试、破坏性压测与红线巡检脚本（赵殷昊维护）。
覆盖 6 大验证：
1. 彻底断网 / API 超时降级兜底压测；
2. 无 API Key 离线运行压测与 21 节点真实工科专业题库 + 选项洗牌 + 密钥脱敏检验；
3. 极端与非法输入容错压测（空值、乱码、SQL 注入字符、负数/超界数值）；
4. 删库冷启动 + 7 步全闭环 + 遗忘曲线今日对齐 + CRUD 删除/归类/重置库 + 考试倒排 + Word/MD 导出校验；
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
    build_study_context_summary_zyh,
    explain_wrong_question_zyh,
    fetch_readme_snippet_zyh,
    generate_learning_roadmap_zyh,
    generate_node_quiz_zyh,
    generate_readme_guide_zyh,
    get_ai_provider_presets_zyh,
    get_roadmap_presets_zyh,
    load_env_config_zyh,
    mask_secret_zyh,
    save_env_config_zyh,
    shuffle_quiz_options_zyh,
    stream_ai_tutor_reply_zyh,
    test_ai_connection_zyh,
)
from services.data_bridge import (
    add_local_resource_zyh,
    apply_quiz_and_update_zyh,
    assign_resource_subject_zyh,
    batch_toggle_tasks_done_zyh,
    delete_knowledge_node_zyh,
    delete_resource_zyh,
    delete_subject_zyh,
    ensure_backend_db_zyh,
    export_database_backup_json_zyh,
    generate_initial_plan_zyh,
    get_database_overview_zyh,
    has_prereq_cycle_zyh,
    import_database_backup_json_zyh,
    load_critical_path_zyh,
    load_due_reviews_zyh,
    load_global_due_reviews_zyh,
    load_global_study_stats_zyh,
    load_nodes_zyh,
    load_overdue_tasks_zyh,
    load_quiz_history_zyh,
    load_recommended_resources_zyh,
    load_resources_zyh,
    load_retention_curve_zyh,
    load_review_forecast_zyh,
    load_subjects_zyh,
    load_tasks_zyh,
    persist_resource_note_zyh,
    reset_demo_database_zyh,
    save_generated_roadmap_zyh,
    search_resources_bridge_zyh,
    toggle_task_done_zyh,
    trigger_dynamic_replan_zyh,
    upsert_knowledge_node_zyh,
)
from services.exporter import (
    build_docx_report_bytes_zyh,
    build_global_docx_report_bytes_zyh,
    build_global_markdown_report_zyh,
    build_ics_calendar_zyh,
    build_markdown_report_zyh,
    build_nodes_csv_bytes_zyh,
    build_wrong_book_markdown_zyh,
)
from services.mock_provider import get_mock_sample_questions_zyh, get_node_question_bank_zyh
from ui.dashboard import (
    build_dag_figure_zyh,
    build_daily_workload_figure_zyh,
    build_mastery_figure_zyh,
    build_quiz_trend_figure_zyh,
    build_retention_figure_zyh,
    build_review_forecast_figure_zyh,
    build_subject_comparison_figure_zyh,
    extract_selected_dag_node_zyh,
)
from ui.export_view import check_backend_ready_zyh
from ui.planner_view import calc_exam_budget_hint_zyh, calc_pomodoro_remaining_zyh
from ui.quiz_view import build_flashcard_deck_zyh, extract_wrong_review_questions_zyh
from ui.resources_view import (
    format_difficulty_filter_zyh,
    sort_resources_list_zyh,
    sort_search_results_by_relevance_zyh,
)
from ui.styles import (
    format_datetime_cn_zyh,
    format_plan_reason_zyh,
    format_source_badge_md_zyh,
    format_source_cn_zyh,
    format_tag_cn_zyh,
    format_theme_preset_label_zyh,
    format_theme_short_label_zyh,
    get_theme_preset_names_zyh,
    is_seed_disclaimer_note_zyh,
    sanitize_badge_text_zyh,
    sanitize_resource_desc_zyh,
)


def test_offline_and_timeout_stress_zyh(tmp_db: str) -> None:
    """压测 1：模拟彻底断网与超时，验证检索缓存降级、真实专业题库、选项洗牌与密钥脱敏。"""
    assert mask_secret_zyh("") == "未配置"
    assert mask_secret_zyh("abcdef1234567890") == "****7890"
    assert "abcdef" not in mask_secret_zyh("abcdef1234567890")

    # 校验 .env 持久化写入（保留注释与其他 Token、留空不覆盖旧密钥）
    tmp_env_path = os.path.join(os.path.dirname(tmp_db), ".env.test")
    with open(tmp_env_path, "w", encoding="utf-8") as f_env:
        f_env.write("# 测试注释\nGITHUB_TOKEN=gh_keep_me\n")
    with patch.dict(os.environ, {"AI_API_KEY": "", "AI_BASE_URL": "", "AI_MODEL": "", "GITHUB_TOKEN": ""}, clear=False):
        assert save_env_config_zyh(
            api_key="demo-key-9988",
            base_url="https://api.deepseek.com/v1",
            model="deepseek-chat",
            env_path=tmp_env_path,
        ) is True
        cfg1 = load_env_config_zyh(tmp_env_path)
        assert cfg1["AI_API_KEY"] == "demo-key-9988"
        assert cfg1["AI_BASE_URL"] == "https://api.deepseek.com/v1"
        assert cfg1["AI_MODEL"] == "deepseek-chat"
        assert cfg1["GITHUB_TOKEN"] == "gh_keep_me"
        # 仅改模型名、留空密钥时必须保留原密钥
        assert save_env_config_zyh(api_key="", base_url="", model="glm-4-flash", env_path=tmp_env_path) is True
        cfg2 = load_env_config_zyh(tmp_env_path)
        assert cfg2["AI_API_KEY"] == "demo-key-9988" and cfg2["AI_MODEL"] == "glm-4-flash"

    bank = get_node_question_bank_zyh()
    assert len(bank) == 33, f"专业题库应覆盖 5 学科共 33 个核心节点，实际 {len(bank)}"
    answer_letters = set()
    for node_name, qs in bank.items():
        assert len(qs) == 3, f"{node_name} 题量应为 3"
        for q in qs:
            assert len(q["options"]) == 4 and q["answer"] in q["options"]
            answer_letters.add(q["answer"][0])
    assert answer_letters == {"A", "B", "C", "D"}, f"答案分布应覆盖 A/B/C/D，实际 {answer_letters}"

    # 校验 Gitee 仓库 README 拉取支持
    class _FakeResp_zyh:
        """用于单测 Gitee README 拉取的轻量响应桩。"""

        status_code = 200
        text = "# Gitee Demo Repo\n高质量中文教程"

    seen_urls: list[str] = []

    def _fake_get_zyh(url: str, **kwargs: object) -> _FakeResp_zyh:
        """记录被请求的 raw README 地址并返回模拟 200 内容。"""
        del kwargs
        seen_urls.append(url)
        return _FakeResp_zyh()

    with patch("requests.get", side_effect=_fake_get_zyh):
        gitee_readme = fetch_readme_snippet_zyh("https://gitee.com/Hughie-Jau/cs-study-planner")
        assert "Gitee Demo Repo" in gitee_readme
        assert any("gitee.com/Hughie-Jau/cs-study-planner/raw/" in u for u in seen_urls)

    assert len(get_roadmap_presets_zyh()) == 5
    assert len(get_ai_provider_presets_zyh()) == 5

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
        assert all(nd["name"] in bank for nd in rm["nodes"]), "计网专业模板节点应全部直连 33 节点专业题库"

        qz = generate_node_quiz_zyh("Python核心", "函数基础", "掌握形参与作用域", num_questions=3)
        assert qz["ok"] is True and qz["mode"] == "offline" and len(qz["questions"]) == 3
        for q in qz["questions"]:
            assert len(q["options"]) == 4 and q["answer"] in q["options"]
            shuffled = shuffle_quiz_options_zyh(q, seed_key="test-seed")
            assert shuffled["answer"] in shuffled["options"]
            assert [o[:2] for o in shuffled["options"]] == ["A.", "B.", "C.", "D."]

        sample_custom = get_mock_sample_questions_zyh("TCP可靠传输与拥塞控制", subject="计算机网络")
        assert len(sample_custom) == 3 and all("SM-2" not in q["question"] for q in sample_custom)

        # 流式 AI 学习教练离线数据驱动测试
        py_nodes = load_nodes_zyh("Python核心", db_path=tmp_db)
        py_due = load_due_reviews_zyh("Python核心", db_path=tmp_db)
        py_hist = load_quiz_history_zyh("Python核心", db_path=tmp_db)
        ctx_str = build_study_context_summary_zyh("Python核心", py_nodes, py_due, py_hist)
        assert "Python核心" in ctx_str
        t_mode, t_stream = stream_ai_tutor_reply_zyh("今晚先复习什么", "Python核心", py_nodes, py_due, py_hist)
        t_reply = "".join(t_stream)
        assert t_mode == "offline" and "Python核心" in t_reply and len(t_reply) > 60


def test_invalid_inputs_stress_zyh(tmp_db: str) -> None:
    """压测 2：空输入、乱码、SQL 注入字符、负数与越界数值容错测试。"""
    assert search_resources_bridge_zyh("", db_path=tmp_db)["items"] is not None
    sqli_res = search_resources_bridge_zyh("' OR 1=1 --", prefer_live=False, db_path=tmp_db)
    assert sqli_res["items"] == []

    before_tasks = load_tasks_zyh("Python核心", db_path=tmp_db)
    for bad_hours in (-5.0, 0.0, 9999.0):
        bad_replan = trigger_dynamic_replan_zyh("Python核心", bad_hours, db_path=tmp_db)
        assert bad_replan["ok"] is False
    assert load_tasks_zyh("Python核心", db_path=tmp_db) == before_tasks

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
    assert assign_resource_subject_zyh(-1, "Python核心", db_path=tmp_db) is False
    assert delete_resource_zyh(-1, db_path=tmp_db) is False
    assert delete_subject_zyh("不存在的学科", db_path=tmp_db) is False

    # GitHub 刷榜生僻字乱码与超长简介清洗校验
    spam_desc = "个人收藏书籍列表" + ("\u3000" * 50) + " ==礠緢舝揽躋瑥玮獺捈遍縤湑玤怃顷橲誕鞀" * 100
    cleaned_spam = sanitize_resource_desc_zyh(spam_desc)
    assert cleaned_spam == "个人收藏书籍列表" and len(cleaned_spam) <= 165
    assert len(sanitize_resource_desc_zyh("测试简介" * 200)) <= 165
    assert "[" not in sanitize_badge_text_zyh("bad[tag]:name")
    assert format_tag_cn_zyh("tutorial") == "教程"
    presets = get_theme_preset_names_zyh()
    assert len(presets) == 4 and all(format_theme_preset_label_zyh(p) for p in presets)
    assert all(len(format_theme_short_label_zyh(p)) == 2 for p in presets)
    assert "调整每日学时" in format_plan_reason_zyh("触发：hours_changed")
    assert format_datetime_cn_zyh("2026-12-01T19:33:12") == "12月01日 19:33"
    assert is_seed_disclaimer_note_zyh("人工精选静态导航；stars 非实时统计") is True
    assert is_seed_disclaimer_note_zyh("个人笔记：复习装饰器") is False
    ranked = sort_search_results_by_relevance_zyh(
        [
            {"title": "ohmyzsh/ohmyzsh", "description": "shell framework", "tags": [], "quality_score": 99.7},
            {"title": "Python-100-Days", "description": "Python tutorial", "tags": ["python"], "quality_score": 88.0},
        ],
        "Python",
    )
    assert ranked[0]["title"] == "Python-100-Days"
    assert format_difficulty_filter_zyh("全部") == "全部难度"
    assert format_difficulty_filter_zyh("beginner") == "入门"
    sorted_by_stars = sort_resources_list_zyh(
        [
            {"title": "A", "quality_score": 95, "stars": 10, "difficulty": "advanced"},
            {"title": "B", "quality_score": 80, "stars": 500, "difficulty": "beginner"},
        ],
        "星标最多",
    )
    assert sorted_by_stars[0]["title"] == "B"
    sorted_by_diff = sort_resources_list_zyh(sorted_by_stars, "难度由浅入深")
    assert sorted_by_diff[0]["difficulty"] == "beginner"


def test_cold_start_full_loop_zyh(tmp_db: str) -> None:
    """压测 3：冷启动 -> 建路线 -> 排程 -> 低分补弱 -> 高分加速 -> 打卡联动 -> 曲线对齐 -> CRUD -> 导出校验。"""
    assert ensure_backend_db_zyh(tmp_db) is True
    subjects, connected = load_subjects_zyh(tmp_db)
    assert connected is True and subjects == ["Python核心", "数据结构", "MySQL"]

    # 校验遗忘曲线 D+0 与到期提醒 current_retention 严格一致
    py_nodes = load_nodes_zyh("Python核心", db_path=tmp_db)
    due = load_due_reviews_zyh("Python核心", db_path=tmp_db)
    assert len(due) >= 1
    for d_node in due:
        aligned = load_retention_curve_zyh(
            d_node["ef"], d_node["interval_days"], days_ahead=14, last_reviewed_at=d_node["last_reviewed_at"]
        )
        assert len(aligned) == 15
        assert aligned[0]["retention"] == d_node["current_retention"], (
            f"D+0 保留率不一致: curve={aligned[0]['retention']} vs due={d_node['current_retention']}"
        )

    # 考试倒排预算测算校验
    budget = calc_exam_budget_hint_zyh(py_nodes, date.today() + timedelta(days=5), 1.0)
    assert budget["remaining_hours"] > 0 and budget["days_left"] == 5 and budget["on_track"] is False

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

    # 打卡持久化 + pending 节点自动推进为 learning + 重排保留已完成任务
    first_task = replan_fast["tasks"][0]
    assert toggle_task_done_zyh(first_task["id"], True, db_path=tmp_db, node_id=first_task["node_id"]) is True
    os_nodes_after = load_nodes_zyh("操作系统", db_path=tmp_db)
    ticked_node = next(n for n in os_nodes_after if n["id"] == first_task["node_id"])
    assert ticked_node["status"] == "learning"
    after_replan = trigger_dynamic_replan_zyh("操作系统", 1.0, trigger_reason="hours_changed", db_path=tmp_db)
    assert after_replan["ok"] is True
    all_os_tasks = load_tasks_zyh("操作系统", db_path=tmp_db)
    assert any(t["id"] == first_task["id"] and t["completed"] == 1 for t in all_os_tasks)

    # 跨学科资源归类 + 删除资源 + 级联删除学科
    assert add_local_resource_zyh(
        {
            "title": "临时跨学科仓库",
            "url": "https://github.com/example/temp-repo",
            "source": "github",
            "subject": "跨学科关键词",
            "description": "用于测试归类与删除",
            "stars": 120,
            "language": "Python",
            "difficulty": "beginner",
            "tags": ["tutorial"],
            "quality_score": 82.0,
            "status": "todo",
            "notes": "",
            "updated_at": date.today().isoformat(),
        },
        db_path=tmp_db,
    ) == 1
    all_res = load_resources_zyh(subject="", db_path=tmp_db)
    temp_res = next(r for r in all_res if r["url"] == "https://github.com/example/temp-repo")
    assert assign_resource_subject_zyh(temp_res["id"], "Python核心", db_path=tmp_db) is True
    assert any(r["id"] == temp_res["id"] for r in load_resources_zyh(subject="Python核心", db_path=tmp_db))
    assert delete_resource_zyh(temp_res["id"], db_path=tmp_db) is True
    assert not any(r["id"] == temp_res["id"] for r in load_resources_zyh(subject="", db_path=tmp_db))

    assert delete_subject_zyh("操作系统", db_path=tmp_db) is True
    subjs_after_del, _ = load_subjects_zyh(tmp_db)
    assert "操作系统" not in subjs_after_del

    # 看板图表 + 推荐 + Markdown/Word 导出校验
    py_tasks = load_tasks_zyh("Python核心", db_path=tmp_db)
    py_hist = load_quiz_history_zyh("Python核心", db_path=tmp_db)
    curve = load_retention_curve_zyh(2.5, 6, 14)
    assert len(curve) == 15 and curve[0]["retention"] == 100
    ret_opt = build_retention_figure_zyh(py_nodes)
    assert ret_opt["series"] and "markArea" in ret_opt["series"][0]
    pie_opt = build_mastery_figure_zyh(py_nodes)
    assert "title" in pie_opt and "%" in pie_opt["title"]["text"]
    build_quiz_trend_figure_zyh(py_hist)
    dag_opt = build_dag_figure_zyh(py_nodes)
    assert dag_opt["series"] and len(dag_opt["series"][0]["data"]) == len(py_nodes)
    assert len(dag_opt["series"][0]["links"]) >= len(py_nodes) - 1
    assert dag_opt["series"][0].get("selectedMode") == "single"

    class _MockEvent_zyh:
        """用于单测 ECharts DAG 节点点击事件解析的轻量桩对象。"""

        def __init__(self, selected_groups: list[dict]) -> None:
            """初始化模拟选中事件字典。"""
            self.selection = {"selected": selected_groups}

    picked = extract_selected_dag_node_zyh(
        _MockEvent_zyh([{"data_type": "node", "data_indices": [0]}]), dag_opt, py_nodes
    )
    assert picked is not None and picked["name"] == dag_opt["series"][0]["data"][0]["name"]
    assert extract_selected_dag_node_zyh(
        _MockEvent_zyh([{"data_type": "edge", "data_indices": [0]}]), dag_opt, py_nodes
    ) is None

    weak_node = next(n for n in py_nodes if n["status"] == "weak")
    mastered_node = next(n for n in py_nodes if n["status"] == "mastered")
    assert load_recommended_resources_zyh(weak_node["id"], db_path=tmp_db)["strategy"] == "补弱入门推荐"
    assert load_recommended_resources_zyh(mastered_node["id"], db_path=tmp_db)["strategy"] == "进阶实战推荐"

    md_text = build_markdown_report_zyh("Python核心", py_nodes, py_tasks, py_hist, due_nodes=due)
    assert "Python核心" in md_text and "高危遗忘" in md_text
    docx_bytes = build_docx_report_bytes_zyh("Python核心", py_nodes, py_tasks, py_hist, due_nodes=due)
    parsed_doc = Document(io.BytesIO(docx_bytes))
    assert len(parsed_doc.paragraphs) >= 6 and len(parsed_doc.tables) == 2

    # 新增功能 1：自定义知识点 CRUD（新增、重命名同步依赖与日程、环依赖拦截、删除与末节点保护）
    ok_add, _ = upsert_knowledge_node_zyh(
        "Python核心",
        "装饰器进阶",
        "掌握函数闭包与装饰器语法糖",
        ["函数基础"],
        2.0,
        3,
        db_path=tmp_db,
    )
    assert ok_add is True
    nodes_after_add = load_nodes_zyh("Python核心", db_path=tmp_db)
    added_node = next(n for n in nodes_after_add if n["name"] == "装饰器进阶")
    assert has_prereq_cycle_zyh(nodes_after_add, "函数基础", ["装饰器进阶"], old_name="函数基础") is True
    ok_cycle, _ = upsert_knowledge_node_zyh(
        "Python核心",
        "函数基础",
        "制造环依赖测试",
        ["装饰器进阶"],
        1.5,
        2,
        node_id=next(n["id"] for n in nodes_after_add if n["name"] == "函数基础"),
        db_path=tmp_db,
    )
    assert ok_cycle is False
    ok_edit, _ = upsert_knowledge_node_zyh(
        "Python核心",
        "装饰器与闭包",
        "更新名称测试",
        ["函数基础"],
        2.5,
        4,
        node_id=added_node["id"],
        db_path=tmp_db,
    )
    assert ok_edit is True
    assert any(n["name"] == "装饰器与闭包" for n in load_nodes_zyh("Python核心", db_path=tmp_db))
    ok_del_node, _ = delete_knowledge_node_zyh(added_node["id"], "Python核心", db_path=tmp_db)
    assert ok_del_node is True
    assert not any(n["name"] == "装饰器与闭包" for n in load_nodes_zyh("Python核心", db_path=tmp_db))

    # 新增功能 2：错题回炉提取与离线 AI 错因剖析
    drill_qs = extract_wrong_review_questions_zyh("Python核心", py_hist, filter_node="全部知识点")
    assert len(drill_qs) >= 1 and all(len(q["options"]) == 4 and q["answer"] in q["options"] for q in drill_qs)
    with patch(
        "services.ai_helper.load_env_config_zyh",
        return_value={"AI_API_KEY": "", "AI_BASE_URL": "", "AI_MODEL": "", "GITHUB_TOKEN": ""},
    ):
        exp_pack = explain_wrong_question_zyh("Python核心", "函数基础", py_hist[0]["wrong_details"][0])
        assert exp_pack["ok"] is True and exp_pack["mode"] == "offline" and exp_pack["root_cause"]

    # 新增功能 3：.ics 日历导出与 JSON 全量备份/恢复（含非法备份回滚保护）
    ics_text = build_ics_calendar_zyh("Python核心", py_tasks).decode("utf-8")
    assert "BEGIN:VCALENDAR" in ics_text and "BEGIN:VEVENT" in ics_text and "BEGIN:VALARM" in ics_text
    backup_bytes = export_database_backup_json_zyh(tmp_db)
    ok_bad_imp, _ = import_database_backup_json_zyh(b"{not valid json", db_path=tmp_db)
    assert ok_bad_imp is False
    ok_good_imp, _ = import_database_backup_json_zyh(backup_bytes, db_path=tmp_db)
    assert ok_good_imp is True

    # 跨学科全局遗忘预警 & 番茄钟计时辅助
    global_due = load_global_due_reviews_zyh(tmp_db)
    assert len(global_due) >= 1 and all("subject" in d for d in global_due)
    rem_s, rem_fmt = calc_pomodoro_remaining_zyh(1000.0, 0, True, 925.0)
    assert rem_s == 75 and rem_fmt == "01:15"

    # M4/M5 对接校验：Gitee 来源徽章/标签、8 科 42 条种子、考试截止日预警、关键路径与 7 天复习预测
    assert "Gitee" in format_source_badge_md_zyh("gitee")
    assert format_source_cn_zyh("gitee") == "Gitee 开源"
    all_seed_res = load_resources_zyh(subject="", db_path=tmp_db)
    seed_subjects = {r.get("subject") for r in all_seed_res}
    assert len(all_seed_res) >= 42 and {"计算机网络", "操作系统", "算法与竞赛", "PyTorch深度学习", "Linux与Docker"} <= seed_subjects
    cp_res = load_critical_path_zyh(py_nodes)
    assert cp_res["has_cycle"] is False and cp_res["total_hours"] > 0 and len(cp_res["path"]) == len(py_nodes)
    fc_7 = load_review_forecast_zyh(subject="", days=7, db_path=tmp_db)
    assert len(fc_7) == 7 and any(r["due_count"] > 0 for r in fc_7)
    fc_opt = build_review_forecast_figure_zyh(fc_7)
    assert len(fc_opt["series"]) == 1
    assert isinstance(load_overdue_tasks_zyh(subject="Python核心", db_path=tmp_db), list)
    bridge_src = (ROOT_DIR / "services" / "data_bridge.py").read_text(encoding="utf-8")
    assert "sqlite3.connect(" not in bridge_src, "data_bridge.py 应保持零裸 SQL，全部委托 core/ 原生接口"
    tight_replan = trigger_dynamic_replan_zyh(
        "Python核心",
        1.0,
        trigger_reason="hours_changed",
        exam_date=(date.today() + timedelta(days=1)).isoformat(),
        db_path=tmp_db,
    )
    assert tight_replan["ok"] is True
    assert any("考试截止日预警" in a for a in tight_replan.get("adjustments") or [])

    # 全面升级项校验：批量打卡、全科聚合统计、数据库体检、双新图、闪卡优先级、CSV/错题本/全科总报告
    pending_py_tasks = [t for t in load_tasks_zyh("Python核心", db_path=tmp_db) if not t.get("completed")][:2]
    if pending_py_tasks:
        assert batch_toggle_tasks_done_zyh(pending_py_tasks, completed=True, db_path=tmp_db) == len(pending_py_tasks)
    g_stats = load_global_study_stats_zyh(db_path=tmp_db)
    assert g_stats["subject_count"] >= 3 and g_stats["total_nodes"] >= 21 and len(g_stats["per_subject"]) >= 3
    db_ov = get_database_overview_zyh(db_path=tmp_db)
    assert db_ov["exists"] is True and db_ov["resources"] >= 30 and db_ov["knowledge_nodes"] >= 21
    cmp_opt = build_subject_comparison_figure_zyh(g_stats)
    assert len(cmp_opt["series"]) == 3
    wl_opt = build_daily_workload_figure_zyh(load_tasks_zyh("Python核心", db_path=tmp_db), daily_hours=2.0)
    assert len(wl_opt["series"]) == 2
    fc_deck = build_flashcard_deck_zyh("Python核心", py_nodes, due_nodes=due)
    assert len(fc_deck) == len(py_nodes) and (fc_deck[0]["is_due"] or fc_deck[0]["status"] == "weak")
    csv_bytes = build_nodes_csv_bytes_zyh("Python核心", py_nodes)
    assert csv_bytes.startswith(b"\xef\xbb\xbf") and "Python核心" in csv_bytes.decode("utf-8-sig")
    wb_md = build_wrong_book_markdown_zyh("Python核心", py_hist)
    assert "考前错题精编本" in wb_md
    g_md = build_global_markdown_report_zyh(g_stats, global_due=global_due)
    assert "全学科综合学情总报告" in g_md
    g_docx = build_global_docx_report_bytes_zyh(g_stats, global_due=global_due)
    parsed_gdoc = Document(io.BytesIO(g_docx))
    assert len(parsed_gdoc.tables) == 1 and len(parsed_gdoc.paragraphs) >= 4

    # 一键重置演示库校验
    assert reset_demo_database_zyh(tmp_db) is True
    reset_subjs, reset_conn = load_subjects_zyh(tmp_db)
    assert reset_conn is True and reset_subjs == ["Python核心", "数据结构", "MySQL"]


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
        f"- 压测覆盖：断网缓存降级、33节点99题专业题库/洗牌/密钥脱敏、Gitee README、流式AI教练、闪卡优先级、全科统计与双新图、CRUD/批量打卡、CSV/错题本/Word/MD/.ics/全科报告导出"
    )


if __name__ == "__main__":
    main_zyh()
