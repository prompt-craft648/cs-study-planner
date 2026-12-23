# -*- coding: utf-8 -*-
"""
报告导出与系统设置页面（赵殷昊维护）。
性能优化版：后端模块自检结果内存缓存、Word 导出有界 TTL 缓存、
报告在线预览按需动态展开、数据重置与 AI 设置卡各自独立 @st.fragment 局部刷新。
所有自定义函数严格以 _zyh 结尾。
"""

from datetime import date
import importlib
import json
import sys
from typing import Any
import streamlit as st

from services.ai_helper import (
    get_ai_provider_presets_zyh,
    load_env_config_zyh,
    mask_secret_zyh,
    save_env_config_zyh,
    test_ai_connection_zyh,
)
from services.data_bridge import (
    export_database_backup_json_zyh,
    get_database_overview_zyh,
    import_database_backup_json_zyh,
    load_due_reviews_zyh,
    load_global_due_reviews_zyh,
    load_global_study_stats_zyh,
    reset_demo_database_zyh,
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
from ui.styles import render_page_header_zyh

_BACKEND_READY_CACHE: dict[str, bool] | None = None


def check_backend_ready_zyh() -> dict[str, bool]:
    """检测后端 core 5 个模块是否已全部实现并可正常导入（结果进程级缓存，避免每次交互重复 import）。"""
    global _BACKEND_READY_CACHE
    if _BACKEND_READY_CACHE is not None and all(_BACKEND_READY_CACHE.values()):
        return dict(_BACKEND_READY_CACHE)
    modules = ["core.models", "core.database", "core.fetcher", "core.forgetting", "core.planner"]
    status_map: dict[str, bool] = {}
    for mod in modules:
        try:
            importlib.import_module(mod)
            status_map[mod] = True
        except Exception:
            status_map[mod] = False
    _BACKEND_READY_CACHE = status_map
    return dict(status_map)


@st.cache_data(ttl="10m", max_entries=20, show_spinner=False)
def build_cached_docx_zyh(payload_json: str) -> bytes:
    """按内容快照有界缓存单学科 Word (.docx) 报告字节流，避免重复构造文档。"""
    data = json.loads(payload_json)
    return build_docx_report_bytes_zyh(
        data["subject"],
        data["nodes"],
        data["tasks"],
        data["quiz_history"],
        due_nodes=data["due_nodes"],
    )


@st.cache_data(ttl="10m", max_entries=10, show_spinner=False)
def build_cached_global_docx_zyh(payload_json: str) -> bytes:
    """按内容快照有界缓存全学科综合 Word (.docx) 报告字节流。"""
    data = json.loads(payload_json)
    return build_global_docx_report_bytes_zyh(data["global_stats"], global_due=data["global_due"])


@st.fragment
def render_report_export_fragment_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    due_nodes: list[dict[str, Any]],
) -> None:
    """局部刷新片段：支持单学科与全学科报告切换导出（Word / MD / .ics / CSV / 错题本）与在线预览。"""
    with st.container(border=True):
        st.markdown("##### :material/description: 学习规划与错题复习报告")
        scope = st.segmented_control(
            "报告导出范围",
            options=["当前学科报告", "全学科总览报告"],
            default="当前学科报告",
            required=True,
            label_visibility="collapsed",
            key=f"export_scope_{subject}",
        )

        if scope == "当前学科报告":
            st.caption(f"当前导出学科：**{subject}**（含复习预警、SM-2 参数表、学习日程、CSV 明细与错题本）")
            md_text = build_markdown_report_zyh(subject, nodes, tasks, quiz_history, due_nodes=due_nodes)
            payload_json = json.dumps(
                {
                    "subject": subject,
                    "nodes": nodes,
                    "tasks": tasks,
                    "quiz_history": quiz_history,
                    "due_nodes": due_nodes,
                },
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            )
            b_docx, b_md, b_ics = st.columns(3, gap="small")
            with b_docx:
                st.download_button(
                    label="Word 报告",
                    icon=":material/article:",
                    data=lambda snap=payload_json: build_cached_docx_zyh(snap),
                    file_name=f"{subject}_学习规划与复习报告.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    on_click="ignore",
                    width="stretch",
                    type="primary",
                )
            with b_md:
                st.download_button(
                    label="Markdown",
                    icon=":material/code:",
                    data=lambda: md_text.encode("utf-8"),
                    file_name=f"{subject}_学习规划与复习报告.md",
                    mime="text/markdown",
                    on_click="ignore",
                    width="stretch",
                )
            with b_ics:
                st.download_button(
                    label="日历 (.ics)",
                    icon=":material/event:",
                    data=lambda: build_ics_calendar_zyh(subject, tasks),
                    file_name=f"{subject}_学习规划日程.ics",
                    mime="text/calendar",
                    on_click="ignore",
                    width="stretch",
                )

            b_csv, b_wb = st.columns(2, gap="small")
            with b_csv:
                st.download_button(
                    label="参数明细表 (.csv)",
                    icon=":material/table_view:",
                    data=lambda: build_nodes_csv_bytes_zyh(subject, nodes),
                    file_name=f"{subject}_知识点SM2参数表.csv",
                    mime="text/csv",
                    on_click="ignore",
                    width="stretch",
                )
            with b_wb:
                st.download_button(
                    label="错题精编本 (.md)",
                    icon=":material/history_edu:",
                    data=lambda: build_wrong_book_markdown_zyh(subject, quiz_history).encode("utf-8"),
                    file_name=f"{subject}_考前错题精编本.md",
                    mime="text/markdown",
                    on_click="ignore",
                    width="stretch",
                )
        else:
            g_stats = load_global_study_stats_zyh()
            g_due = load_global_due_reviews_zyh()
            st.caption(
                f"跨学科汇总导出：覆盖全部 **{g_stats.get('subject_count', 0)}** 门学科、"
                f"**{g_stats.get('total_nodes', 0)}** 个知识点与全站遗忘预警清单。"
            )
            md_text = build_global_markdown_report_zyh(g_stats, global_due=g_due)
            g_payload = json.dumps(
                {"global_stats": g_stats, "global_due": g_due},
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            )
            g_docx, g_md = st.columns(2, gap="small")
            with g_docx:
                st.download_button(
                    label="导出全学科 Word 总报告",
                    icon=":material/article:",
                    data=lambda snap=g_payload: build_cached_global_docx_zyh(snap),
                    file_name=f"CS-Planner_全学科综合学情报告_{date.today().isoformat()}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    on_click="ignore",
                    width="stretch",
                    type="primary",
                )
            with g_md:
                st.download_button(
                    label="导出全学科 Markdown 总报告",
                    icon=":material/code:",
                    data=lambda: md_text.encode("utf-8"),
                    file_name=f"CS-Planner_全学科综合学情报告_{date.today().isoformat()}.md",
                    mime="text/markdown",
                    on_click="ignore",
                    width="stretch",
                )

        preview_exp = st.expander("在线预览报告正文", icon=":material/visibility:", on_change="rerun")
        if preview_exp.open:
            with preview_exp:
                st.markdown(md_text)


@st.fragment
def render_backup_restore_fragment_zyh() -> None:
    """局部刷新片段：全量 JSON 学习数据备份下载与上传恢复，不牵连右侧 AI 配置。"""
    with st.container(border=True):
        st.markdown("##### :material/backup: 学习数据全量备份与恢复")
        st.caption("导出完整 SQLite 学习记录（含资源笔记、图谱、日程与错题），支持跨设备迁移恢复。")
        st.download_button(
            label="导出全量 JSON 备份",
            icon=":material/cloud_download:",
            data=export_database_backup_json_zyh,
            file_name=f"cs_planner_backup_{date.today().isoformat()}.json",
            mime="application/json",
            on_click="ignore",
            width="stretch",
        )
        uploaded = st.file_uploader(
            "从 JSON 备份恢复全部学习数据",
            type=["json"],
            key="db_backup_uploader",
        )
        if uploaded is not None:
            st.warning(
                "导入备份将覆盖当前本地全部学习数据，请确认文件来源可信。",
                icon=":material/warning:",
            )
            if st.button(
                "确认导入并覆盖当前本地数据",
                icon=":material/restore:",
                type="primary",
                width="stretch",
                key="confirm_import_backup_btn",
            ):
                ok, msg = import_database_backup_json_zyh(uploaded.getvalue())
                if ok:
                    for k in (
                        "last_search_pack",
                        "generated_quizzes",
                        "last_quiz_results",
                        "last_replan_adjustments",
                        "wrong_drill_pack",
                        "last_wrong_drill_result",
                        "ai_tutor_chats",
                    ):
                        st.session_state.pop(k, None)
                    st.toast(msg, icon=":material/check_circle:")
                    st.rerun(scope="app")
                else:
                    st.error(msg, icon=":material/error:")


@st.fragment
def render_reset_db_fragment_zyh() -> None:
    """局部刷新片段：勾选确认框仅即时点亮本卡片内的重置按钮，不闪烁整页。"""
    with st.container(border=True):
        st.markdown("##### :material/restart_alt: 学习数据重置")
        st.caption("将本地数据库恢复为干净的初始示例学习数据，并把所有复习日期重新对齐到今天。")
        confirm_reset = st.checkbox("我确认清空当前本地改动并恢复初始数据", key="confirm_reset_demo_db")
        if st.button(
            "恢复初始学习数据",
            icon=":material/refresh:",
            disabled=not confirm_reset,
            width="stretch",
        ):
            if reset_demo_database_zyh():
                for k in (
                    "last_search_pack",
                    "generated_quizzes",
                    "last_quiz_results",
                    "last_replan_adjustments",
                    "wrong_drill_pack",
                    "last_wrong_drill_result",
                    "ai_tutor_chats",
                ):
                    st.session_state.pop(k, None)
                st.toast("本地数据已重置并重新对齐到今日！", icon=":material/check_circle:")
                st.rerun(scope="app")
            else:
                st.error("重置数据库失败，请检查文件是否被其他进程占用。", icon=":material/error:")


@st.fragment
def render_ai_config_fragment_zyh(env_cfg: dict[str, str]) -> None:
    """局部刷新片段：提供 5 大主流大模型服务商一键预设、本地 .env 持久化脱敏保存与 API 连通测试。"""
    env_cfg = load_env_config_zyh()
    with st.container(border=True):
        st.markdown("##### :material/smart_toy: AI 模型服务设置")
        env_key_raw = env_cfg.get("AI_API_KEY", "")
        session_key_raw = st.session_state.get("ai_api_key", "")
        if session_key_raw:
            st.badge(f"当前使用临时密钥（{mask_secret_zyh(session_key_raw)}）", icon=":material/key:", color="blue")
        elif env_key_raw:
            st.badge(f"已从本地配置文件安全加载（{mask_secret_zyh(env_key_raw)}）", icon=":material/verified_user:", color="green")
        else:
            st.badge("未配置密钥（自动使用本地专业题库与离线教练）", icon=":material/cloud_off:", color="orange")

        saved_notice = st.session_state.pop("_ai_cfg_saved_notice", None)
        if saved_notice:
            st.success(saved_notice, icon=":material/check_circle:")

        presets = get_ai_provider_presets_zyh()
        picked_provider = st.pills(
            "一键填入主流 OpenAI 兼容服务商",
            options=list(presets.keys()),
            selection_mode="single",
            key="ai_provider_preset_pills",
        )
        if picked_provider and picked_provider != st.session_state.get("_last_ai_provider"):
            st.session_state["_last_ai_provider"] = picked_provider
            cfg_p = presets[picked_provider]
            st.session_state["ai_base_url"] = cfg_p["base_url"]
            st.session_state["ai_model"] = cfg_p["model"]
            st.session_state["ai_cfg_base_url_input"] = cfg_p["base_url"]
            st.session_state["ai_cfg_model_input"] = cfg_p["model"]
        elif not picked_provider:
            st.session_state["_last_ai_provider"] = None

        if picked_provider and picked_provider in presets:
            st.caption(f"预设说明：{presets[picked_provider]['hint']}")
        else:
            st.caption("点击保存将持久化写入本机 .env（不入 Git、不向浏览器明文回显），下次打开自动生效。")

        st.session_state.setdefault(
            "ai_cfg_base_url_input",
            st.session_state.get("ai_base_url", env_cfg.get("AI_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/")),
        )
        st.session_state.setdefault(
            "ai_cfg_model_input",
            st.session_state.get("ai_model", env_cfg.get("AI_MODEL", "glm-4-flash")),
        )

        with st.form("ai_config_form"):
            api_key_input = st.text_input(
                "API 密钥（留空沿用已保存密钥）",
                value="",
                type="password",
                placeholder="输入新密钥点击保存即可持久生效；留空沿用已保存密钥",
            )
            base_url = st.text_input(
                "接口地址（Base URL）",
                key="ai_cfg_base_url_input",
            )
            model_name = st.text_input(
                "模型名称",
                key="ai_cfg_model_input",
            )
            c_save, c_test = st.columns(2, gap="small")
            save_clicked = c_save.form_submit_button("保存设置", icon=":material/save:", width="stretch")
            test_clicked = c_test.form_submit_button("测试连接", icon=":material/wifi_tethering:", width="stretch")

            if save_clicked or test_clicked:
                typed_key = api_key_input.strip()
                clean_url = base_url.strip()
                clean_model = model_name.strip()
                st.session_state["ai_base_url"] = clean_url
                st.session_state["ai_model"] = clean_model
                effective_test_key = typed_key or st.session_state.get("ai_api_key", "") or env_key_raw
                if save_clicked:
                    persisted = save_env_config_zyh(
                        api_key=typed_key,
                        base_url=clean_url,
                        model=clean_model,
                    )
                    if persisted:
                        st.session_state.pop("ai_api_key", None)
                        st.session_state["_ai_cfg_saved_notice"] = (
                            "设置已持久化保存到本地 .env（下次打开自动加载，密钥脱敏不外显）！"
                        )
                        st.toast("AI 设置已保存到本地 .env！", icon=":material/check_circle:")
                        st.rerun()
                    else:
                        if typed_key:
                            st.session_state["ai_api_key"] = typed_key
                        st.warning("写入本地 .env 失败，已仅在当前会话临时生效。", icon=":material/warning:")
                if test_clicked:
                    with st.spinner("正在验证 API 连通性..."):
                        test_res = test_ai_connection_zyh(effective_test_key, clean_url, clean_model)
                    if test_res.get("ok"):
                        st.success(test_res.get("message", "连接成功"), icon=":material/check_circle:")
                    else:
                        st.warning(test_res.get("message", "未连通，当前将继续使用离线专业题库"), icon=":material/warning:")


def render_export_settings_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
) -> None:
    """渲染报告导出、脱敏 AI 模型设置、数据重置与折叠式系统自检页面。"""
    render_page_header_zyh(
        title="报告导出与系统设置",
        subtitle="支持单科/全科报告、CSV 与日历导出，多模型一键预设与本地数据库体检维护",
        icon=":material/tune:",
        badges=[
            ("Word / MD / CSV / .ics", ":material/download:", "blue"),
            ("JSON 备份 + 密钥脱敏", ":material/shield:", "green"),
        ],
    )

    env_cfg = load_env_config_zyh()
    due_nodes = load_due_reviews_zyh(subject)

    col_l, col_r = st.columns(2, gap="medium")
    with col_l:
        render_report_export_fragment_zyh(subject, nodes, tasks, quiz_history, due_nodes)
        render_backup_restore_fragment_zyh()
        render_reset_db_fragment_zyh()

    with col_r:
        render_ai_config_fragment_zyh(env_cfg)

        backend_status = check_backend_ready_zyh()
        ready_cnt = sum(1 for v in backend_status.values() if v)
        total_cnt = len(backend_status)
        db_info = get_database_overview_zyh()
        with st.container(border=True):
            st.markdown(f"##### :material/memory: 系统引擎与本地数据体检（{ready_cnt}/{total_cnt} 正常）")
            with st.grid(3, gap="small"):
                st.metric("在学学科", f"{db_info['subjects']} 门", border=True, height="stretch")
                st.metric("知识点 / 资源", f"{db_info['knowledge_nodes']} / {db_info['resources']}", border=True, height="stretch")
                st.metric("日程 / 测验", f"{db_info['daily_tasks']} / {db_info['quiz_records']}", border=True, height="stretch")
            st.caption(
                f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} · "
                f"Streamlit {st.__version__} · SQLite 体积 {db_info['size_kb']} KB"
            )
            with st.container(horizontal=True):
                for mod_name, is_ready in backend_status.items():
                    st.badge(
                        mod_name,
                        icon=":material/check_circle:" if is_ready else ":material/hourglass_empty:",
                        color="green" if is_ready else "gray",
                    )
            if ready_cnt == total_cnt:
                st.caption(f"全部 {ready_cnt}/{total_cnt} 个本地核心引擎模块正常就绪，支持离线稳定运行。")
            else:
                st.warning(f"当前仅 {ready_cnt}/{total_cnt} 个核心模块就绪，缺失部分将自动降级。")
