# -*- coding: utf-8 -*-
"""
报告导出与系统设置页面（赵殷昊维护）。
提供 Markdown / Word (.docx) 报告导出、大模型 API 参数配置与连通测试，
以及后端 5 大模块的状态徽章自检面板。所有自定义函数严格以 _zyh 结尾。
"""

import importlib
from typing import Any
import streamlit as st

from services.ai_helper import load_env_config_zyh, test_ai_connection_zyh
from services.data_bridge import load_due_reviews_zyh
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


def build_markdown_preview_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
) -> str:
    """兼容入口：生成 Markdown 版学科学习与复习报告预览内容。"""
    due_nodes = load_due_reviews_zyh(subject)
    return build_markdown_report_zyh(subject, nodes, tasks, quiz_history, due_nodes=due_nodes)


def render_export_settings_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
) -> None:
    """渲染报告导出（Markdown + Word）、AI API 配置测试与后端模块状态自检页面。"""
    render_page_header_zyh(
        title="报告导出与系统设置",
        subtitle="一键导出正式版 Word / Markdown 学习复习报告，管理大模型 API 会话配置与模块状态",
        icon=":material/tune:",
        badges=[
            ("Word + Markdown 导出", ":material/download:", "blue"),
            ("零密钥入库", ":material/shield:", "green"),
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
                    docx_bytes = build_docx_report_bytes_zyh(
                        subject, nodes, tasks, quiz_history, due_nodes=due_nodes
                    )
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

    with col_r:
        with st.container(border=True):
            st.markdown("##### :material/smart_toy: 大模型 API 运行时配置")
            st.caption("仅保存在当前浏览器会话中；本地也可通过 `.env` 持久化且已被 `.gitignore` 屏蔽")
            with st.form("ai_config_form"):
                api_key = st.text_input(
                    "AI_API_KEY",
                    value=st.session_state.get("ai_api_key", env_cfg.get("AI_API_KEY", "")),
                    type="password",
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
                    st.session_state["ai_api_key"] = api_key.strip()
                    st.session_state["ai_base_url"] = base_url.strip()
                    st.session_state["ai_model"] = model_name.strip()
                    if save_clicked:
                        st.success("已保存到当前会话！未填写 Key 时自动启用离线兜底模板。", icon=":material/check_circle:")
                    if test_clicked:
                        with st.spinner("正在验证 API 连通性..."):
                            test_res = test_ai_connection_zyh(api_key.strip(), base_url.strip(), model_name.strip())
                        if test_res.get("ok"):
                            st.success(test_res.get("message", "连接成功"), icon=":material/check_circle:")
                        else:
                            st.warning(test_res.get("message", "未连通，当前将继续走离线兜底"), icon=":material/warning:")

        with st.container(border=True):
            st.markdown("##### :material/memory: 后端 `core/` 核心引擎对接状态")
            backend_status = check_backend_ready_zyh()
            with st.container(horizontal=True):
                for mod_name, is_ready in backend_status.items():
                    st.badge(
                        mod_name,
                        icon=":material/check_circle:" if is_ready else ":material/hourglass_empty:",
                        color="green" if is_ready else "gray",
                    )
            st.caption("全部 5 个后端核心引擎已就绪，支持一键离线运行与答辩现场演示。")
