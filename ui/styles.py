# -*- coding: utf-8 -*-
"""
界面样式与状态徽章格式化工具（赵殷昊维护）。
保持克制、清晰的浅色工科看板视觉风格，所有函数严格以 _zyh 结尾。
"""

import streamlit as st


def inject_custom_css_zyh() -> None:
    """向 Streamlit 页面注入简洁现代的卡片与排版样式。"""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 4.2rem;
            padding-bottom: 2.5rem;
            max-width: 1180px;
        }
        .kpi-card {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 14px 16px;
        }
        .kpi-label {
            color: #475569;
            font-size: 0.85rem;
            margin-bottom: 4px;
        }
        .kpi-value {
            color: #0f172a;
            font-size: 1.55rem;
            font-weight: 700;
        }
        .res-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-left: 4px solid #2563eb;
            border-radius: 8px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def format_node_status_zyh(status: str) -> str:
    """将数据库知识点状态枚举转换为中文展示标签。"""
    mapping = {
        "mastered": "已掌握",
        "learning": "学习中",
        "weak": "薄弱待补",
        "pending": "未开始",
    }
    return mapping.get(status, status or "未知")


def format_task_type_zyh(task_type: str) -> str:
    """将日程任务类型枚举转换为中文标签。"""
    mapping = {
        "learn": "新学任务",
        "review": "遗忘复习",
        "remedial": "卡壳补弱",
    }
    return mapping.get(task_type, task_type or "任务")
