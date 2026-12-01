# -*- coding: utf-8 -*-
"""
报告导出与系统设置页面（赵殷昊维护）。
提供 Markdown 与 Word (.docx) 复习报告一键导出、大模型 API 配置连通测试及后端模块全检。
"""

import importlib
from typing import Any
import streamlit as st

from services.ai_helper import load_env_config_zyh, test_ai_connection_zyh
from services.data_bridge import load_due_reviews_zyh
from services.exporter import build_docx_report_bytes_zyh, build_markdown_report_zyh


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
    st.subheader("报告导出与系统设置")
    env_cfg = load_env_config_zyh()
    due_nodes = load_due_reviews_zyh(subject)

    col_l, col_r = st.columns(2)
    with col_l:
        st.markdown("#### 1. 学习与错题复习报告导出")
        md_text = build_markdown_report_zyh(subject, nodes, tasks, quiz_history, due_nodes=due_nodes)
        b_md, b_docx = st.columns(2)
        with b_md:
            st.download_button(
                label="下载 Markdown 报告 (.md)",
                data=md_text.encode("utf-8"),
                file_name=f"{subject}_学习规划与复习报告.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with b_docx:
            try:
                docx_bytes = build_docx_report_bytes_zyh(
                    subject, nodes, tasks, quiz_history, due_nodes=due_nodes
                )
                st.download_button(
                    label="下载 Word 正式报告 (.docx)",
                    data=docx_bytes,
                    file_name=f"{subject}_学习规划与复习报告.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True,
                    type="primary",
                )
            except Exception as exc:
                st.error(f"生成 Word 报告失败：{exc}")

        with st.expander("在线预览报告正文"):
            st.markdown(md_text)

    with col_r:
        st.markdown("#### 2. 大模型 API 运行时配置（仅保存在当前会话）")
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
            c_save, c_test = st.columns(2)
            save_clicked = c_save.form_submit_button("保存会话配置", use_container_width=True)
            test_clicked = c_test.form_submit_button("测试 API 连接", use_container_width=True)

            if save_clicked or test_clicked:
                st.session_state["ai_api_key"] = api_key.strip()
                st.session_state["ai_base_url"] = base_url.strip()
                st.session_state["ai_model"] = model_name.strip()
                if save_clicked:
                    st.success("已保存到当前会话！未填写 Key 时自动启用离线兜底模板。")
                if test_clicked:
                    with st.spinner("正在验证 API 连通性..."):
                        test_res = test_ai_connection_zyh(api_key.strip(), base_url.strip(), model_name.strip())
                    if test_res.get("ok"):
                        st.success(test_res.get("message", "连接成功"))
                    else:
                        st.warning(test_res.get("message", "未连通，当前将继续走离线兜底"))

        st.markdown("#### 3. 后端 `core/` 模块对接状态自检")
        backend_status = check_backend_ready_zyh()
        for mod_name, is_ready in backend_status.items():
            mark = "✅ 已就绪" if is_ready else "⏳ 待交付"
            st.write(f"- `{mod_name}`：{mark}")
