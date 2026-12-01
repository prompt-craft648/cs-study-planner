# -*- coding: utf-8 -*-
"""
LN4 先锋暗黑 × 荧光青柠视觉组件与状态标签模块（赵殷昊维护）。
灵感源自 landonorris.com（Awwwards SOTY）：深炭黑碳纤维质感、#D2FF00 荧光青柠高能点睛、
等宽 F1 遥测数据排版与细腻微交互，所有自定义函数严格以 _zyh 结尾。
"""

from html import escape
import streamlit as st


def inject_custom_css_zyh() -> None:
    """注入 LN4 高对比度主按钮、呼吸遥测指示灯与碳纤维微光卡片动效。"""
    st.html(
        """
        <style>
        /* 主按钮荧光青柠底配深炭黑粗字（确保极高对比度与 LN4 标志性视觉） */
        button[kind="primary"],
        button[data-testid="stBaseButton-primary"],
        button[data-testid="stBaseButton-primaryFormSubmit"] {
            background-color: #D2FF00 !important;
            color: #111112 !important;
            border: 1px solid #D2FF00 !important;
            font-weight: 700 !important;
            letter-spacing: 0.03em !important;
            transition: transform 0.16s ease, box-shadow 0.2s ease, background-color 0.16s ease !important;
        }
        button[kind="primary"]:hover,
        button[data-testid="stBaseButton-primary"]:hover,
        button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
            background-color: #E2FF4D !important;
            color: #09090A !important;
            box-shadow: 0 0 20px rgba(210, 255, 0, 0.35) !important;
            transform: translateY(-1px) !important;
        }
        button[kind="primary"] p,
        button[data-testid="stBaseButton-primary"] p,
        button[data-testid="stBaseButton-primaryFormSubmit"] p,
        button[kind="primary"] span,
        button[data-testid="stBaseButton-primary"] span,
        button[data-testid="stBaseButton-primaryFormSubmit"] span {
            color: #111112 !important;
            font-weight: 700 !important;
        }

        /* 次级按钮与链接按钮暗色工业质感 + 荧光青柠悬停边 */
        button[kind="secondary"],
        button[data-testid="stBaseButton-secondary"],
        a[data-testid="stBaseLinkButton-secondary"] {
            border-color: #2E302B !important;
            transition: border-color 0.18s ease, box-shadow 0.18s ease !important;
        }
        button[kind="secondary"]:hover,
        button[data-testid="stBaseButton-secondary"]:hover,
        a[data-testid="stBaseLinkButton-secondary"]:hover {
            border-color: #D2FF00 !important;
            color: #D2FF00 !important;
            box-shadow: 0 0 12px rgba(210, 255, 0, 0.16) !important;
        }

        /* 边框卡片悬停微光效果 */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {
            border-color: rgba(210, 255, 0, 0.38) !important;
        }

        /* Metric KPI 卡片碳纤深底 + 荧光数值强调 */
        div[data-testid="stMetric"] {
            background: linear-gradient(155deg, #1B1C19 0%, #141513 100%) !important;
            border-color: #2E302B !important;
            transition: border-color 0.2s ease, transform 0.18s ease;
        }
        div[data-testid="stMetric"]:hover {
            border-color: rgba(210, 255, 0, 0.55) !important;
            transform: translateY(-2px);
        }
        div[data-testid="stMetricValue"] {
            letter-spacing: -0.02em;
        }

        /* 进度条荧光青柠高光 */
        div[data-testid="stProgress"] div[role="progressbar"] > div {
            background: linear-gradient(90deg, #00F0B5 0%, #D2FF00 100%) !important;
        }

        /* 侧边栏单选激活态锐利高亮 */
        section[data-testid="stSidebar"] label[data-baseweb="radio"] {
            border-radius: 6px;
            padding: 6px 10px;
            transition: background-color 0.15s ease;
        }
        section[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {
            background-color: rgba(210, 255, 0, 0.08);
        }

        /* LN4 风格页面 Hero 横幅与呼吸遥测灯 */
        @keyframes ln4Pulse {
            0%, 100% { opacity: 1; box-shadow: 0 0 0 0 rgba(210, 255, 0, 0.7); }
            50% { opacity: 0.65; box-shadow: 0 0 0 6px rgba(210, 255, 0, 0); }
        }
        .ln4-hero {
            position: relative;
            overflow: hidden;
            background:
                radial-gradient(circle at 92% -10%, rgba(210, 255, 0, 0.18), transparent 46%),
                linear-gradient(135deg, #181917 0%, #111112 65%, #161814 100%);
            border: 1px solid #2E302B;
            border-left: 3px solid #D2FF00;
            border-radius: 6px;
            padding: 20px 24px 18px 24px;
            margin-bottom: 14px;
        }
        .ln4-hero::after {
            content: "";
            position: absolute;
            inset: 0;
            background-image:
                linear-gradient(rgba(255, 255, 255, 0.025) 1px, transparent 1px),
                linear-gradient(90deg, rgba(255, 255, 255, 0.025) 1px, transparent 1px);
            background-size: 24px 24px;
            pointer-events: none;
        }
        .ln4-hero-inner {
            position: relative;
            z-index: 1;
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            gap: 16px;
            flex-wrap: wrap;
        }
        .ln4-kicker {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.16em;
            text-transform: uppercase;
            color: #D2FF00;
            margin-bottom: 8px;
        }
        .ln4-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #D2FF00;
            display: inline-block;
            animation: ln4Pulse 2s infinite;
        }
        .ln4-title {
            font-family: 'Syne', 'Space Grotesk', 'Microsoft YaHei', sans-serif;
            font-size: 26px;
            font-weight: 800;
            line-height: 1.18;
            letter-spacing: -0.02em;
            color: #F4F5F0;
            margin: 0 0 6px 0;
        }
        .ln4-sub {
            font-size: 13.5px;
            color: #989B92;
            margin: 0;
        }
        .ln4-pills {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            align-items: center;
        }
        .ln4-pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.06em;
            padding: 4px 10px;
            border-radius: 3px;
            border: 1px solid #353831;
            background: rgba(17, 17, 18, 0.78);
            color: #E5E7DF;
        }
        .ln4-pill-lime {
            border-color: rgba(210, 255, 0, 0.55);
            color: #D2FF00;
            background: rgba(210, 255, 0, 0.09);
        }
        .ln4-brand {
            background: linear-gradient(135deg, #191B17 0%, #0E0F0E 100%);
            border: 1px solid #2A2C27;
            border-top: 2px solid #D2FF00;
            border-radius: 6px;
            padding: 14px 14px 12px 14px;
            margin-bottom: 12px;
        }
        .ln4-brand-code {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px;
            letter-spacing: 0.18em;
            color: #D2FF00;
            display: flex;
            align-items: center;
            gap: 6px;
            margin-bottom: 4px;
        }
        .ln4-brand-name {
            font-family: 'Syne', 'Space Grotesk', sans-serif;
            font-size: 20px;
            font-weight: 800;
            letter-spacing: 0.04em;
            color: #F4F5F0;
            line-height: 1.1;
        }
        .ln4-brand-tag {
            font-size: 11.5px;
            color: #8F9389;
            margin-top: 4px;
        }
        </style>
        """
    )


def render_sidebar_brand_zyh() -> None:
    """渲染侧边栏顶部 LN4 赛号遥测风格品牌徽标块。"""
    st.html(
        """
        <div class="ln4-brand">
            <div class="ln4-brand-code"><span class="ln4-dot"></span>SYS // CS-04 TELEMETRY</div>
            <div class="ln4-brand-name">CS-PLANNER</div>
            <div class="ln4-brand-tag">工科多源学习资源与动态规划引擎</div>
        </div>
        """
    )


def format_node_status_zyh(status: str) -> str:
    """将数据库知识点状态枚举转换为中文展示文本。"""
    mapping = {
        "mastered": "已掌握",
        "learning": "学习中",
        "weak": "薄弱待补",
        "pending": "未开始",
    }
    return mapping.get(status, status or "未知")


def format_node_badge_md_zyh(status: str) -> str:
    """返回知识点状态的 Markdown 语义彩色徽章。"""
    mapping = {
        "mastered": ":green-badge[:material/check_circle: 已掌握]",
        "learning": ":blue-badge[:material/autorenew: 学习中]",
        "weak": ":red-badge[:material/priority_high: 薄弱待补]",
        "pending": ":gray-badge[:material/schedule: 未开始]",
    }
    return mapping.get(status, f":gray-badge[{status or '未知'}]")


def format_task_type_zyh(task_type: str) -> str:
    """将日程任务类型枚举转换为中文标签。"""
    mapping = {
        "learn": "新学任务",
        "review": "遗忘复习",
        "remedial": "卡壳补弱",
    }
    return mapping.get(task_type, task_type or "任务")


def format_task_badge_md_zyh(task_type: str) -> str:
    """返回日程任务类型的 Markdown 语义彩色徽章。"""
    mapping = {
        "remedial": ":red-badge[:material/healing: 卡壳补弱]",
        "review": ":orange-badge[:material/history: 遗忘复习]",
        "learn": ":blue-badge[:material/auto_stories: 新学任务]",
    }
    return mapping.get(task_type, f":gray-badge[{task_type or '任务'}]")


def format_source_badge_md_zyh(source: str) -> str:
    """返回多源资源类型的 Markdown 语义彩色徽章。"""
    mapping = {
        "github": ":violet-badge[:material/code: GitHub]",
        "curated": ":blue-badge[:material/verified: 精选导航]",
        "local_note": ":green-badge[:material/description: 本地笔记]",
    }
    return mapping.get(source, f":gray-badge[{source or '其他'}]")


def render_page_header_zyh(
    title: str,
    subtitle: str,
    icon: str,
    badges: list[tuple[str, str, str]] | None = None,
) -> None:
    """渲染 LN4 碳纤维遥测风页面 Hero 横幅：实时脉冲灯、大标题与技术状态胶囊。"""
    code_map = {
        ":material/dashboard:": "TELEMETRY // 01 · LEARNING DASHBOARD",
        ":material/explore:": "RADAR // 02 · MULTI-SOURCE HUB",
        ":material/calendar_month:": "STRATEGY // 03 · DYNAMIC PLANNER",
        ":material/quiz:": "SIMULATOR // 04 · AI QUIZ & SM-2",
        ":material/tune:": "CONTROL // 05 · EXPORT & SYSTEM",
    }
    kicker = code_map.get(icon, "TELEMETRY // CS-PLANNER")
    pills_html = ""
    if badges:
        parts = []
        for idx, (label, _, _) in enumerate(badges):
            cls = "ln4-pill ln4-pill-lime" if idx == 0 else "ln4-pill"
            parts.append(f'<span class="{cls}">{escape(label)}</span>')
        pills_html = f'<div class="ln4-pills">{"".join(parts)}</div>'

    st.html(
        f"""
        <div class="ln4-hero">
            <div class="ln4-hero-inner">
                <div>
                    <div class="ln4-kicker"><span class="ln4-dot"></span>{escape(kicker)}</div>
                    <h1 class="ln4-title">{escape(title)}</h1>
                    <p class="ln4-sub">{escape(subtitle)}</p>
                </div>
                {pills_html}
            </div>
        </div>
        """
    )
