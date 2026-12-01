# -*- coding: utf-8 -*-
"""
报告导出与系统设置页面（赵殷昊维护）。
提供带缓存的 Markdown / Word (.docx) 报告导出、脱敏不回显明文密钥的 API 运行时配置与测试、
答辩前一键重置演示数据库以及后端 5 大核心引擎实时状态自检。
所有自定义函数严格以 _zyh 结尾。
"""

import importlib
import json
from typing import Any
import streamlit as st

from services.ai_helper import load_env_config_zyh, mask_secret_zyh, test_ai_connection_zyh
from services.data_bridge import load_due_reviews_zyh, reset_demo_database_zyh
from services.exporter import build_docx_report_bytes_zyh, build_markdown_report_zyh
from ui.styles import render_page_header_zyh


def check_backend_ready_zyh() -> dict[str, bool]:
    """检测李政负责的后端 core 5 个模块是否已全部实现并可正常导入。"""
    modules = ["core.models", "core.database", "core.fetcher", "core.forgetting", "core.planner"]
    status_map: dict[str, bool] = {}
    for mod in modules:
        try:
            importlib.import_module(mod)
            status_map[mod] = True
        except Exception:
            status_map[mod] = False
    return status_map


@st.cache_data(show_spinner=False)
def build_cached_docx_zyh(payload_json: str) -> bytes:
    """按内容快照缓存 Word (.docx) 报告生成字节流，避免页面常规刷新时重复构造文档。"""
    data = json.loads(payload_json)
    return build_docx_report_bytes_zyh(
        data["subject"],
        data["nodes"],
        data["tasks"],
        data["quiz_history"],
        due_nodes=data["due_nodes"],
    )


def render_export_settings_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
) -> None:
    """渲染报告导出（Markdown + 缓存 Word）、脱敏 API 配置、一键重置演示库与模块状态自检页面。"""
    render_page_header_zyh(
        title="报告导出与系统设置",
        subtitle="导出正式版 Word / Markdown 报告、脱敏管理大模型配置，以及一键复位演示数据库",
        icon=":material/tune:",
        badges=[
            ("Word + Markdown 导出", ":material/download:", "blue"),
            ("密钥脱敏零回显", ":material/shield:", "green"),
        ],
    )

    env_cfg = load_env_config_zyh()
    due_nodes = load_due_reviews_zyh(subject)

    col_l, col_r = st.columns(2, gap="medium")
    with col_l:
        with st.container(border=True):
            st.markdown("##### :material/description: 学习规划与错题复习报告导出")
            st.caption(f"当前导出学科：**{subject}**（含高危复习预警、SM-2 参数表、动态日程与错题本）")
            md_text = build_markdown_report_zyh(subject, nodes, tasks, quiz_history, due_nodes=due_nodes)
            b_md, b_docx = st.columns(2, gap="small")
            with b_md:
                st.download_button(
                    label="下载 Markdown (.md)",
                    icon=":material/code:",
                    data=md_text.encode("utf-8"),
                    file_name=f"{subject}_学习规划与复习报告.md",
                    mime="text/markdown",
                    width="stretch",
                )
            with b_docx:
                try:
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
                    docx_bytes = build_cached_docx_zyh(payload_json)
                    st.download_button(
                        label="下载 Word 正式版 (.docx)",
                        icon=":material/article:",
                        data=docx_bytes,
                        file_name=f"{subject}_学习规划与复习报告.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        width="stretch",
                        type="primary",
                    )
                except Exception as exc:
                    st.error(f"生成 Word 报告失败：{exc}", icon=":material/error:")

            with st.expander("在线预览报告正文", icon=":material/visibility:"):
                st.markdown(md_text)

        with st.container(border=True):
            st.markdown("##### :material/restart_alt: 演示环境维护（答辩前数据复位）")
            st.caption("一键重建本地 SQLite 演示库，将三科演示节点的复习日期重新对齐到今日，解决演示数据过期问题。")
            confirm_reset = st.checkbox("我确认清空当前本地改动并重建干净演示数据", key="confirm_reset_demo_db")
            if st.button(
                "一键重置演示数据库",
                icon=":material/refresh:",
                disabled=not confirm_reset,
                width="stretch",
            ):
                if reset_demo_database_zyh():
                    for k in ("last_search_pack", "generated_quizzes", "last_quiz_results", "last_replan_adjustments"):
                        st.session_state.pop(k, None)
                    st.toast("演示数据库已重置并重新对齐到今日！", icon=":material/check_circle:")
                    st.rerun()
                else:
                    st.error("重置数据库失败，请检查文件是否被其他进程占用。", icon=":material/error:")

    with col_r:
        with st.container(border=True):
            st.markdown("##### :material/smart_toy: 大模型 API 运行时配置")
            env_key_raw = env_cfg.get("AI_API_KEY", "")
            session_key_raw = st.session_state.get("ai_api_key", "")
            if session_key_raw:
                st.badge(f"当前使用会话覆盖密钥（{mask_secret_zyh(session_key_raw)}）", icon=":material/key:", color="blue")
            elif env_key_raw:
                st.badge(f"已从本地 .env 安全加载（{mask_secret_zyh(env_key_raw)}）", icon=":material/verified_user:", color="green")
            else:
                st.badge("未配置密钥（自动启用 21 节点离线专业题库）", icon=":material/cloud_off:", color="orange")

            st.caption("为保障安全，本地 `.env` 密钥仅在服务端使用，绝不向浏览器明文回显；输入框留空即可沿用 `.env`。")
            with st.form("ai_config_form"):
                api_key_input = st.text_input(
                    "临时覆盖 AI_API_KEY（可选）",
                    value="",
                    type="password",
                    placeholder="留空沿用本地 .env 密钥；如需临时更换请粘贴新 Key",
                )
                base_url = st.text_input(
                    "AI_BASE_URL",
                    value=st.session_state.get("ai_base_url", env_cfg.get("AI_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/")),
                )
                model_name = st.text_input(
                    "AI_MODEL",
                    value=st.session_state.get("ai_model", env_cfg.get("AI_MODEL", "glm-4-flash")),
                )
                c_save, c_test = st.columns(2, gap="small")
                save_clicked = c_save.form_submit_button("保存会话配置", icon=":material/save:", width="stretch")
                test_clicked = c_test.form_submit_button("测试 API 连接", icon=":material/wifi_tethering:", width="stretch")

                if save_clicked or test_clicked:
                    if api_key_input.strip():
                        st.session_state["ai_api_key"] = api_key_input.strip()
                    st.session_state["ai_base_url"] = base_url.strip()
                    st.session_state["ai_model"] = model_name.strip()
                    effective_test_key = api_key_input.strip() or st.session_state.get("ai_api_key", "")
                    if save_clicked:
                        st.success("会话配置已更新！（输入框留空时继续安全沿用本地 .env 密钥）", icon=":material/check_circle:")
                    if test_clicked:
                        with st.spinner("正在验证 API 连通性..."):
                            test_res = test_ai_connection_zyh(effective_test_key, base_url.strip(), model_name.strip())
                        if test_res.get("ok"):
                            st.success(test_res.get("message", "连接成功"), icon=":material/check_circle:")
                        else:
                            st.warning(test_res.get("message", "未连通，当前将继续走离线兜底"), icon=":material/warning:")

        with st.container(border=True):
            st.markdown("##### :material/memory: 后端 `core/` 核心引擎对接状态")
            backend_status = check_backend_ready_zyh()
            ready_cnt = sum(1 for v in backend_status.values() if v)
            total_cnt = len(backend_status)
            with st.container(horizontal=True):
                for mod_name, is_ready in backend_status.items():
                    st.badge(
                        mod_name,
                        icon=":material/check_circle:" if is_ready else ":material/hourglass_empty:",
                        color="green" if is_ready else "gray",
                    )
            if ready_cnt == total_cnt:
                st.caption(f"实时检测：全部 {ready_cnt}/{total_cnt} 个后端核心引擎已就绪，支持离线运行与现场答辩演示。")
            else:
                st.warning(f"实时检测：仅 {ready_cnt}/{total_cnt} 个后端引擎就绪，缺失模块已自动切换兜底模式。")
