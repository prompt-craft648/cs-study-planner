# -*- coding: utf-8 -*-
"""
报告导出与系统设置页面（赵殷昊维护）。
提供学习规划与错题复习报告预览、大模型 API 参数配置与连通测试，以及后端模块对接自检。
"""

import importlib
from typing import Any
import streamlit as st

from services.ai_helper import load_env_config_zyh, test_ai_connection_zyh


def check_backend_ready_zyh() -> dict[str, bool]:
    """检测李政负责的后端 core 模块是否已实现并可正常导入。"""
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
    """生成可供下载的 Markdown 版学科学习与复习报告预览内容。"""
    lines = [
        f"# {subject} · 个人动态学习规划与复习报告",
        "",
        "## 一、知识点掌握概览",
    ]
    for n in nodes:
        lines.append(
            f"- **{n.get('name', '')}**：状态 `{n.get('status', '')}`，"
            f"EF={n.get('ef', 2.5)}，下次复习 `{n.get('next_review_date', '-')}`"
        )
    lines.extend(["", "## 二、当前待执行学习日程"])
    for t in tasks:
        lines.append(
            f"- [{ 'x' if t.get('completed') else ' ' }] {t.get('plan_date', '')} | "
            f"{t.get('node_name', '')} ({t.get('allocated_hours', 1.0)}h) —— {t.get('reason', '')}"
        )
    lines.extend(["", f"## 三、历史测验记录（共 {len(quiz_history)} 次）"])
    for q in quiz_history:
        lines.append(f"- {q.get('node_name', '')}：正确率 {int(float(q.get('score_rate', 0)) * 100)}%")
    return "\n".join(lines)


def render_export_settings_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
) -> None:
    """渲染报告导出、AI API 配置连通测试与后端模块对接检查页面。"""
    st.subheader("报告导出与系统设置")
    env_cfg = load_env_config_zyh()

    col_l, col_r = st.columns(2)
    with col_l:
        st.markdown("#### 1. 学习与复习报告导出")
        md_text = build_markdown_preview_zyh(subject, nodes, tasks, quiz_history)
        st.download_button(
            label="下载 Markdown 复习报告",
            data=md_text.encode("utf-8"),
            file_name=f"{subject}_学习规划与复习报告.md",
            mime="text/markdown",
            use_container_width=True,
        )
        st.caption("阶段四将补充 `python-docx` Word (.docx) 正式版报告导出。")
        with st.expander("预览报告正文"):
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
                value=st.session_state.get("ai_base_url", env_cfg.get("AI_BASE_URL", "https://api.deepseek.com/v1")),
            )
            model_name = st.text_input(
                "AI_MODEL",
                value=st.session_state.get("ai_model", env_cfg.get("AI_MODEL", "deepseek-chat")),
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
            mark = "已就绪" if is_ready else "待李政交付（当前走兜底）"
            st.write(f"- `{mod_name}`：{mark}")
