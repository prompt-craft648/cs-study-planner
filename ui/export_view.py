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
from typing import Any
import streamlit as st

from services.ai_helper import load_env_config_zyh, mask_secret_zyh, test_ai_connection_zyh
from services.data_bridge import (
    export_database_backup_json_zyh,
    import_database_backup_json_zyh,
    load_due_reviews_zyh,
    reset_demo_database_zyh,
)
from services.exporter import (
    build_docx_report_bytes_zyh,
    build_ics_calendar_zyh,
    build_markdown_report_zyh,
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
    """按内容快照有界缓存 Word (.docx) 报告字节流，避免重复构造文档。"""
    data = json.loads(payload_json)
    return build_docx_report_bytes_zyh(
        data["subject"],
        data["nodes"],
        data["tasks"],
        data["quiz_history"],
        due_nodes=data["due_nodes"],
    )


@st.fragment
def render_report_export_fragment_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    due_nodes: list[dict[str, Any]],
) -> None:
    """局部刷新片段：报告导出与在线预览独立局部刷新，展开预览不牵连备份/重置/AI 卡片。"""
    with st.container(border=True):
        st.markdown("##### :material/description: 学习规划与错题复习报告")
        st.caption(f"当前导出学科：**{subject}**（含复习预警、SM-2 参数表、学习日程与错题本）")
        md_text = build_markdown_report_zyh(subject, nodes, tasks, quiz_history, due_nodes=due_nodes)
        b_md, b_docx, b_ics = st.columns(3, gap="small")
        with b_md:
            st.download_button(
                label="导出 Markdown",
                icon=":material/code:",
                data=lambda: md_text.encode("utf-8"),
                file_name=f"{subject}_学习规划与复习报告.md",
                mime="text/markdown",
                on_click="ignore",
                width="stretch",
            )
        with b_docx:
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
            # 延迟生成 Word 文档：仅在用户点击下载瞬间才构建 .docx，页面打开零开销
            st.download_button(
                label="导出 Word 报告",
                icon=":material/article:",
                data=lambda snap=payload_json: build_cached_docx_zyh(snap),
                file_name=f"{subject}_学习规划与复习报告.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                on_click="ignore",
                width="stretch",
                type="primary",
            )
        with b_ics:
            st.download_button(
                label="导出日历 (.ics)",
                icon=":material/event:",
                data=lambda: build_ics_calendar_zyh(subject, tasks),
                file_name=f"{subject}_学习规划日程.ics",
                mime="text/calendar",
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
                    for k in ("last_search_pack", "generated_quizzes", "last_quiz_results", "last_replan_adjustments"):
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
                for k in ("last_search_pack", "generated_quizzes", "last_quiz_results", "last_replan_adjustments"):
                    st.session_state.pop(k, None)
                st.toast("本地数据已重置并重新对齐到今日！", icon=":material/check_circle:")
                st.rerun(scope="app")
            else:
                st.error("重置数据库失败，请检查文件是否被其他进程占用。", icon=":material/error:")


@st.fragment
def render_ai_config_fragment_zyh(env_cfg: dict[str, str]) -> None:
    """局部刷新片段：保存 AI 设置与测试 API 连通仅局部更新本卡片，不牵连左侧报告导出面板。"""
    with st.container(border=True):
        st.markdown("##### :material/smart_toy: AI 模型服务设置")
        env_key_raw = env_cfg.get("AI_API_KEY", "")
        session_key_raw = st.session_state.get("ai_api_key", "")
        if session_key_raw:
            st.badge(f"当前使用临时密钥（{mask_secret_zyh(session_key_raw)}）", icon=":material/key:", color="blue")
        elif env_key_raw:
            st.badge(f"已从本地配置文件安全加载（{mask_secret_zyh(env_key_raw)}）", icon=":material/verified_user:", color="green")
        else:
            st.badge("未配置密钥（自动使用本地专业题库）", icon=":material/cloud_off:", color="orange")

        st.caption("密钥仅在服务端使用，不向浏览器明文回显；留空即可沿用本地配置。")
        with st.form("ai_config_form"):
            api_key_input = st.text_input(
                "API 密钥（临时覆盖，可选）",
                value="",
                type="password",
                placeholder="留空沿用本地配置；需要临时更换再填写",
            )
            base_url = st.text_input(
                "接口地址（Base URL）",
                value=st.session_state.get("ai_base_url", env_cfg.get("AI_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/")),
            )
            model_name = st.text_input(
                "模型名称",
                value=st.session_state.get("ai_model", env_cfg.get("AI_MODEL", "glm-4-flash")),
            )
            c_save, c_test = st.columns(2, gap="small")
            save_clicked = c_save.form_submit_button("保存设置", icon=":material/save:", width="stretch")
            test_clicked = c_test.form_submit_button("测试连接", icon=":material/wifi_tethering:", width="stretch")

            if save_clicked or test_clicked:
                if api_key_input.strip():
                    st.session_state["ai_api_key"] = api_key_input.strip()
                st.session_state["ai_base_url"] = base_url.strip()
                st.session_state["ai_model"] = model_name.strip()
                effective_test_key = api_key_input.strip() or st.session_state.get("ai_api_key", "")
                if save_clicked:
                    st.success("设置已保存！（密钥框留空时继续安全沿用本地配置）", icon=":material/check_circle:")
                if test_clicked:
                    with st.spinner("正在验证 API 连通性..."):
                        test_res = test_ai_connection_zyh(effective_test_key, base_url.strip(), model_name.strip())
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
        subtitle="导出学习与错题复习报告、管理 AI 模型配置以及维护本地学习数据",
        icon=":material/tune:",
        badges=[
            ("Word / MD / .ics 导出", ":material/download:", "blue"),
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
        with st.expander(f"系统运行状态与模块自检（{ready_cnt}/{total_cnt} 正常）", icon=":material/memory:", expanded=False):
            with st.container(horizontal=True):
                for mod_name, is_ready in backend_status.items():
                    st.badge(
                        mod_name,
                        icon=":material/check_circle:" if is_ready else ":material/hourglass_empty:",
                        color="green" if is_ready else "gray",
                    )
            if ready_cnt == total_cnt:
                st.caption(f"全部 {ready_cnt}/{total_cnt} 个本地核心引擎模块正常就绪，支持离线运行。")
            else:
                st.warning(f"当前仅 {ready_cnt}/{total_cnt} 个核心模块就绪，缺失部分将自动降级。")
