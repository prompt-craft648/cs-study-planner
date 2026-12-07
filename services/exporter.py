# -*- coding: utf-8 -*-
"""
个人学习规划与错题复习报告导出服务（赵殷昊维护）。
支持生成单学科/全学科汇总 Markdown 报告、黑白正式风格 Word (.docx) 报告、
UTF-8-BOM CSV 知识点参数明细表、专属错题精编本与 RFC 5545 标准日历 (.ics)。
所有自定义函数严格以 _zyh 结尾。
"""

import csv
from datetime import date, datetime, timedelta
import hashlib
import io
from typing import Any


STATUS_CN_MAP: dict[str, str] = {
    "mastered": "已掌握",
    "learning": "学习中",
    "weak": "薄弱待补",
    "pending": "未开始",
}

TASK_TYPE_CN_MAP: dict[str, str] = {
    "learn": "新学任务",
    "review": "遗忘复习",
    "remedial": "卡壳补弱",
}

SOURCE_CN_MAP: dict[str, str] = {
    "github": "GitHub 开源",
    "gitee": "Gitee 开源",
    "curated": "精选导航",
    "local_note": "本地笔记",
}

DIFFICULTY_CN_MAP: dict[str, str] = {
    "beginner": "入门",
    "intermediate": "进阶",
    "advanced": "高阶",
}

RESOURCE_STATUS_CN_MAP: dict[str, str] = {
    "todo": "待学习",
    "learning": "学习中",
    "done": "已学完",
}

TRIGGER_REASON_CN_MAP: dict[str, str] = {
    "hours_changed": "调整每日学时",
    "initial": "初始拓扑排程",
    "manual": "手动重排",
    "quiz_low": "自测薄弱补强",
    "quiz_high": "自测高分加速",
    "quiz_review": "自测后同步复习",
}


def format_plan_reason_zyh(reason: str) -> str:
    """将后端排程原因中的内部英文触发码与演示占位语转换为可读中文。"""
    text = str(reason or "").strip()
    if not text:
        return "按前置依赖与每日学时自动安排"
    if "离线演示数据" in text:
        return "初始示例学习日程（可根据实际节奏调整学时重排）"
    for code, cn in TRIGGER_REASON_CN_MAP.items():
        text = text.replace(f"触发：{code}", f"来源：{cn}")
        text = text.replace(f"重排原因：{code}", f"重排原因：{cn}")
    return text


def format_status_cn_zyh(status: str) -> str:
    """将知识点状态英文枚举映射为中文说明。"""
    return STATUS_CN_MAP.get(status, status or "未知")


def format_task_type_cn_zyh(task_type: str) -> str:
    """将日程任务类型英文枚举映射为中文说明。"""
    return TASK_TYPE_CN_MAP.get(task_type, task_type or "任务")


def build_markdown_report_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    due_nodes: list[dict[str, Any]] | None = None,
) -> str:
    """生成可供预览与下载的 Markdown 版学科动态规划与错题复习报告。"""
    due_list = due_nodes or []
    mastered = sum(1 for n in nodes if n.get("status") == "mastered")
    weak = sum(1 for n in nodes if n.get("status") == "weak")
    lines = [
        f"# {subject} · 个人动态学习规划与复习报告",
        "",
        f"- 导出日期：{date.today().isoformat()}",
        f"- 知识点总计：{len(nodes)} 个（已掌握 {mastered} 个，薄弱待补 {weak} 个，高危/到期复习 {len(due_list)} 个）",
        "",
        "## 一、高危遗忘与优先复习提醒",
    ]
    if due_list:
        for d in due_list:
            lines.append(
                f"- **{d.get('name', '')}**：当前记忆保留率 `{d.get('current_retention', 0)}%`，"
                f"下次复习日 `{d.get('next_review_date', '-')}`，状态 `{format_status_cn_zyh(d.get('status', ''))}`"
            )
    else:
        lines.append("- 当前暂无低于 70% 记忆警戒线或已逾期的复习节点。")

    lines.extend(["", "## 二、知识点前置图谱与 SM-2 记忆参数"])
    for n in nodes:
        prereq = "、".join(n.get("prerequisites") or []) or "无"
        lines.append(
            f"- **{n.get('name', '')}**（前置：{prereq}）：状态 `{format_status_cn_zyh(n.get('status', ''))}`，"
            f"EF=`{n.get('ef', 2.5)}`，间隔=`{n.get('interval_days', 1)}` 天，"
            f"上次正确率 `{int(float(n.get('last_score', 0)) * 100)}%`，下次复习 `{n.get('next_review_date') or '-'}`"
        )

    lines.extend(["", "## 三、动态学习规划日程表"])
    if tasks:
        for t in tasks:
            mark = "x" if t.get("completed") else " "
            lines.append(
                f"- [{mark}] `{t.get('plan_date', '')}` | **{t.get('node_name', '')}** "
                f"[{format_task_type_cn_zyh(t.get('task_type', ''))} · {t.get('allocated_hours', 1.0)}h] —— {format_plan_reason_zyh(t.get('reason', ''))}"
            )
    else:
        lines.append("- 当前暂无待执行日程任务。")

    lines.extend(["", f"## 四、历史测验记录与错题本（共 {len(quiz_history)} 次）"])
    if quiz_history:
        for q in quiz_history:
            pct = int(float(q.get("score_rate", 0)) * 100)
            lines.append(
                f"- **{q.get('node_name', '')}**（{q.get('created_at', '')}）："
                f"正确率 `{pct}%`（{q.get('correct_count', 0)}/{q.get('total_questions', 0)}）"
            )
            for w in q.get("wrong_details") or []:
                user_ans = w.get("your_answer") or w.get("answer", "")
                lines.append(f"  - 错题：{w.get('question', '')}")
                lines.append(f"    - 你的作答：`{user_ans}` ｜ 正确答案：`{w.get('correct_answer', '')}`")
                if w.get("explanation"):
                    lines.append(f"    - 解析：{w.get('explanation', '')}")
    else:
        lines.append("- 暂无历史测验记录。")
    return "\n".join(lines)


def style_run_zyh(run: Any, font_name: str = "宋体", size_pt: float = 10.5, bold: bool = False) -> None:
    """为 python-docx 文本片段统一设置中文字体、纯黑字色与字号。"""
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.font.color.rgb = RGBColor(0, 0, 0)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), font_name)


def add_heading_zyh(doc: Any, text: str) -> None:
    """向 Word 文档添加简洁黑白黑体一级标题。"""
    from docx.shared import Pt

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    style_run_zyh(p.add_run(text), font_name="黑体", size_pt=12, bold=True)


def build_docx_report_bytes_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    due_nodes: list[dict[str, Any]] | None = None,
) -> bytes:
    """使用 python-docx 生成简洁黑白正式版 Word 学习与错题复习报告，按需延迟导入依赖以加速冷启动。"""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Pt

    due_list = due_nodes or []
    doc = Document()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(10.5)
    normal_style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    # 主标题
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_run_zyh(title_p.add_run(f"《{subject}》动态学习规划与错题复习报告"), font_name="黑体", size_pt=16, bold=True)

    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    mastered = sum(1 for n in nodes if n.get("status") == "mastered")
    weak = sum(1 for n in nodes if n.get("status") == "weak")
    style_run_zyh(
        sub_p.add_run(
            f"生成日期：{date.today().isoformat()}  |  知识点 {len(nodes)} 个（已掌握 {mastered} / 薄弱 {weak} / 待复习 {len(due_list)}）"
        ),
        font_name="宋体",
        size_pt=9.5,
    )

    # 一、高危待复习预警
    add_heading_zyh(doc, "一、高危遗忘与优先复习提醒")
    if due_list:
        for d in due_list:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(3)
            style_run_zyh(
                p.add_run(
                    f"• {d.get('name', '')}：当前记忆保留率 {d.get('current_retention', 0)}%，"
                    f"状态「{format_status_cn_zyh(d.get('status', ''))}」，下次复习日 {d.get('next_review_date') or '-'}"
                ),
                size_pt=10,
            )
    else:
        p = doc.add_paragraph()
        style_run_zyh(p.add_run("当前暂无低于 70% 记忆警戒线或已逾期的知识点。"), size_pt=10)

    # 二、知识点图谱与 SM-2 参数表
    add_heading_zyh(doc, "二、知识点前置图谱与 SM-2 记忆参数")
    if nodes:
        tbl = doc.add_table(rows=1, cols=6)
        tbl.style = "Table Grid"
        headers = ["知识点", "前置依赖", "状态", "EF", "间隔(天)", "下次复习日"]
        for cell, h in zip(tbl.rows[0].cells, headers):
            style_run_zyh(cell.paragraphs[0].add_run(h), font_name="黑体", size_pt=9.5, bold=True)
        for n in nodes:
            row_cells = tbl.add_row().cells
            vals = [
                str(n.get("name", "")),
                "、".join(n.get("prerequisites") or []) or "无",
                format_status_cn_zyh(n.get("status", "")),
                str(n.get("ef", 2.5)),
                str(n.get("interval_days", 1)),
                str(n.get("next_review_date") or "-"),
            ]
            for cell, v in zip(row_cells, vals):
                style_run_zyh(cell.paragraphs[0].add_run(v), size_pt=9.5)

    # 三、动态学习规划日程表
    add_heading_zyh(doc, "三、动态学习规划日程表")
    if tasks:
        tbl_t = doc.add_table(rows=1, cols=5)
        tbl_t.style = "Table Grid"
        t_headers = ["日期", "知识点", "类型", "学时", "状态与排程依据"]
        for cell, h in zip(tbl_t.rows[0].cells, t_headers):
            style_run_zyh(cell.paragraphs[0].add_run(h), font_name="黑体", size_pt=9.5, bold=True)
        for t in tasks:
            row_cells = tbl_t.add_row().cells
            done_txt = "已完成" if t.get("completed") else "待完成"
            vals = [
                str(t.get("plan_date", "")),
                str(t.get("node_name", "")),
                format_task_type_cn_zyh(t.get("task_type", "")),
                f"{t.get('allocated_hours', 1.0)}h",
                f"[{done_txt}] {format_plan_reason_zyh(t.get('reason', ''))}",
            ]
            for cell, v in zip(row_cells, vals):
                style_run_zyh(cell.paragraphs[0].add_run(v), size_pt=9.5)
    else:
        p = doc.add_paragraph()
        style_run_zyh(p.add_run("当前暂无规划任务。"), size_pt=10)

    # 四、历史测验与错题本
    add_heading_zyh(doc, f"四、历史测验记录与错题本（共 {len(quiz_history)} 次）")
    if quiz_history:
        for q in quiz_history:
            pct = int(float(q.get("score_rate", 0)) * 100)
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(2)
            style_run_zyh(
                p.add_run(
                    f"• {q.get('node_name', '')}（{q.get('created_at', '')}）—— "
                    f"正确率 {pct}%（{q.get('correct_count', 0)}/{q.get('total_questions', 0)}）"
                ),
                font_name="宋体",
                size_pt=10,
                bold=True,
            )
            for w in q.get("wrong_details") or []:
                user_ans = w.get("your_answer") or w.get("answer", "")
                pw = doc.add_paragraph()
                pw.paragraph_format.left_indent = Pt(16)
                pw.paragraph_format.space_after = Pt(2)
                style_run_zyh(
                    pw.add_run(
                        f"错题：{w.get('question', '')}\n"
                        f"你的作答：{user_ans} ｜ 正确答案：{w.get('correct_answer', '')}\n"
                        f"解析：{w.get('explanation', '')}"
                    ),
                    size_pt=9.5,
                )
    else:
        p = doc.add_paragraph()
        style_run_zyh(p.add_run("暂无历史测验记录。"), size_pt=10)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def escape_ics_text_zyh(text: str) -> str:
    """按 RFC 5545 规范转义日历字段中的反斜杠、分号、逗号与换行符。"""
    cleaned = str(text or "").replace("\\", "\\\\")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = cleaned.replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")
    return cleaned


def build_ics_calendar_zyh(subject: str, tasks: list[dict[str, Any]]) -> bytes:
    """将指定学科动态学习日程导出为标准 iCalendar (.ics) 文件字节流（含 15 分钟前提醒）。"""
    subj_clean = str(subject or "学习规划").strip() or "学习规划"
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CS-Planner//Study Schedule//CN",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{escape_ics_text_zyh(subj_clean)} 动态学习日程",
    ]
    dtstamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    day_cursor_mins: dict[str, int] = {}

    for idx, task in enumerate(tasks or []):
        plan_date_str = str(task.get("plan_date", "")).strip()
        try:
            day_obj = date.fromisoformat(plan_date_str)
        except ValueError:
            continue

        start_mins = day_cursor_mins.get(plan_date_str, 9 * 60)
        try:
            alloc_hours = float(task.get("allocated_hours", 1.0))
        except (TypeError, ValueError):
            alloc_hours = 1.0
        duration_mins = max(15, min(8 * 60, int(round(alloc_hours * 60))))
        if start_mins >= 23 * 60 + 45:
            start_mins = 9 * 60
        end_mins = min(23 * 60 + 59, start_mins + duration_mins)
        day_cursor_mins[plan_date_str] = end_mins + 15

        start_dt = datetime.combine(day_obj, datetime.min.time()) + timedelta(minutes=start_mins)
        end_dt = datetime.combine(day_obj, datetime.min.time()) + timedelta(minutes=end_mins)
        node_name = str(task.get("node_name", "学习任务")).strip() or "学习任务"
        t_type_cn = format_task_type_cn_zyh(str(task.get("task_type", "learn")))
        done = bool(task.get("completed"))
        reason_cn = format_plan_reason_zyh(str(task.get("reason", "")))
        uid_raw = f"{subj_clean}:{plan_date_str}:{task.get('id', idx)}:{node_name}"
        uid_hash = hashlib.sha1(uid_raw.encode("utf-8")).hexdigest()[:12]

        summary = f"[CS-Planner] {t_type_cn}：{node_name}"
        desc = (
            f"学科：{subj_clean} | 建议学时：{alloc_hours:g}h | "
            f"状态：{'已完成' if done else '待完成'} | 依据：{reason_cn}"
        )

        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid_hash}@cs-study-planner.local",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART:{start_dt.strftime('%Y%m%dT%H%M%S')}",
                f"DTEND:{end_dt.strftime('%Y%m%dT%H%M%S')}",
                f"SUMMARY:{escape_ics_text_zyh(summary)}",
                f"DESCRIPTION:{escape_ics_text_zyh(desc)}",
                f"STATUS:{'COMPLETED' if done else 'CONFIRMED'}",
            ]
        )
        if not done:
            lines.extend(
                [
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    "TRIGGER:-PT15M",
                    f"DESCRIPTION:{escape_ics_text_zyh(f'距离 {node_name} 学习任务开始还有 15 分钟')}",
                    "END:VALARM",
                ]
            )
        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def build_nodes_csv_bytes_zyh(subject: str, nodes: list[dict[str, Any]]) -> bytes:
    """将知识点图谱与 SM-2 复习参数导出为带 UTF-8 BOM 的 CSV 字节流，确保 Excel 直接打开零乱码。"""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["学科", "知识点", "前置依赖", "掌握状态", "难度(1-5)", "预估学时(h)", "熟练度EF", "复习间隔(天)", "上次正确率(%)", "上次复习日", "下次复习日"]
    )
    for n in nodes or []:
        prereq = " / ".join(n.get("prerequisites") or []) or "无"
        last_pct = int(round(float(n.get("last_score", 0.0)) * 100)) if n.get("last_reviewed_at") else 0
        writer.writerow(
            [
                subject,
                str(n.get("name", "")),
                prereq,
                format_status_cn_zyh(str(n.get("status", "pending"))),
                int(n.get("difficulty", 1) or 1),
                float(n.get("estimated_hours", 1.0) or 1.0),
                round(float(n.get("ef", 2.5) or 2.5), 2),
                int(n.get("interval_days", 1) or 1),
                last_pct,
                str(n.get("last_reviewed_at") or "-"),
                str(n.get("next_review_date") or "-"),
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


def build_wrong_book_markdown_zyh(subject: str, quiz_history: list[dict[str, Any]]) -> str:
    """按知识点聚合去重全部历史错题，生成适合考前速览与打印的 Markdown 错题精编本。"""
    grouped: dict[str, list[dict[str, Any]]] = {}
    seen: set[tuple[str, str]] = set()
    for rec in quiz_history or []:
        n_name = str(rec.get("node_name", "未分类节点")).strip() or "未分类节点"
        for w in rec.get("wrong_details") or []:
            stem = str(w.get("question", "")).strip()
            if not stem or (n_name, stem) in seen:
                continue
            seen.add((n_name, stem))
            grouped.setdefault(n_name, []).append(w)

    total_w = sum(len(v) for v in grouped.values())
    lines = [
        f"# 《{subject}》考前错题精编本",
        "",
        f"- 导出日期：{date.today().isoformat()}",
        f"- 覆盖知识点：{len(grouped)} 个 ｜ 去重错题总计：{total_w} 道",
        "",
    ]
    if not grouped:
        lines.append("> 当前学科暂无历史错题记录，继续保持！")
        return "\n".join(lines)

    for node_name, items in grouped.items():
        lines.append(f"## {node_name}（{len(items)} 题）")
        lines.append("")
        for idx, w in enumerate(items, start=1):
            user_ans = w.get("your_answer") or w.get("answer") or "未记录"
            lines.append(f"**{idx}. {w.get('question', '')}**")
            for opt in w.get("options") or []:
                lines.append(f"- {opt}")
            lines.append(f"- 历史误选：`{user_ans}`")
            lines.append(f"- 正确答案：**`{w.get('correct_answer', '')}`**")
            if w.get("explanation"):
                lines.append(f"- 核心解析：{w.get('explanation', '')}")
            lines.append("")
    return "\n".join(lines)


def build_global_markdown_report_zyh(
    global_stats: dict[str, Any],
    global_due: list[dict[str, Any]] | None = None,
) -> str:
    """生成跨全部学科的综合学情汇总 Markdown 报告。"""
    due_list = global_due or []
    per_subj = global_stats.get("per_subject") or []
    lines = [
        "# CS-Planner · 全学科综合学情总报告",
        "",
        f"- 导出日期：{date.today().isoformat()}",
        f"- 在学学科：{global_stats.get('subject_count', 0)} 门 ｜ 总知识点：{global_stats.get('total_nodes', 0)} 个（已掌握 {global_stats.get('total_mastered', 0)} 个，综合掌握率 {global_stats.get('global_mastery_pct', 0)}%）",
        f"- 累计打卡任务：{global_stats.get('total_done_tasks', 0)}/{global_stats.get('total_tasks', 0)} 项（累计投入 {global_stats.get('total_done_hours', 0)}h） ｜ 累计自测：{global_stats.get('total_quizzes', 0)} 次 ｜ 活跃天数：{global_stats.get('active_days', 0)} 天",
        "",
        "## 一、各学科学习进度横向对比",
        "",
        "| 学科 | 知识点数 | 已掌握 | 薄弱项 | 待复习 | 掌握率 | 平均熟练度 EF | 平均正确率 | 累计学时 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for row in per_subj:
        lines.append(
            f"| {row['subject']} | {row['node_count']} | {row['mastered_count']} | {row['weak_count']} | "
            f"{row['due_count']} | {row['mastery_pct']}% | {row['avg_ef']:.2f} | {row['avg_quiz_pct']}% | {row['done_hours']}h |"
        )

    lines.extend(["", f"## 二、全站高危遗忘预警清单（共 {len(due_list)} 项）", ""])
    if due_list:
        for item in due_list[:15]:
            lines.append(
                f"- **[{item.get('subject', '')}] {item.get('name', '')}**：当前记忆保留率 `{item.get('current_retention', 0)}%`，"
                f"状态 `{format_status_cn_zyh(str(item.get('status', '')))}`，下次复习日 `{item.get('next_review_date') or '-'}`"
            )
    else:
        lines.append("- 全站当前暂无跌破 70% 记忆警戒线或逾期的知识点。")
    return "\n".join(lines)


def build_global_docx_report_bytes_zyh(
    global_stats: dict[str, Any],
    global_due: list[dict[str, Any]] | None = None,
) -> bytes:
    """使用 python-docx 生成简洁黑白正式风格的全学科综合学情总报告字节流。"""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Pt

    due_list = global_due or []
    per_subj = global_stats.get("per_subject") or []
    doc = Document()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(10.5)
    normal_style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_run_zyh(title_p.add_run("CS-Planner 全学科综合学情与复习总报告"), font_name="黑体", size_pt=16, bold=True)

    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_run_zyh(
        sub_p.add_run(
            f"生成日期：{date.today().isoformat()}  |  在学 {global_stats.get('subject_count', 0)} 门学科  |  "
            f"综合掌握率 {global_stats.get('global_mastery_pct', 0)}%  |  累计投入 {global_stats.get('total_done_hours', 0)}h"
        ),
        font_name="宋体",
        size_pt=9.5,
    )

    add_heading_zyh(doc, "一、全站各学科学习进度对比表")
    if per_subj:
        tbl = doc.add_table(rows=1, cols=7)
        tbl.style = "Table Grid"
        headers = ["学科", "掌握/总节点", "掌握率", "薄弱/待复习", "平均EF", "平均正确率", "累计学时"]
        for cell, h in zip(tbl.rows[0].cells, headers):
            style_run_zyh(cell.paragraphs[0].add_run(h), font_name="黑体", size_pt=9.5, bold=True)
        for row in per_subj:
            cells = tbl.add_row().cells
            vals = [
                str(row["subject"]),
                f"{row['mastered_count']}/{row['node_count']}",
                f"{row['mastery_pct']}%",
                f"{row['weak_count']}/{row['due_count']}",
                f"{row['avg_ef']:.2f}",
                f"{row['avg_quiz_pct']}%",
                f"{row['done_hours']}h",
            ]
            for cell, v in zip(cells, vals):
                style_run_zyh(cell.paragraphs[0].add_run(v), size_pt=9.5)

    add_heading_zyh(doc, f"二、跨学科高危遗忘预警清单（共 {len(due_list)} 项）")
    if due_list:
        for item in due_list[:15]:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(3)
            style_run_zyh(
                p.add_run(
                    f"• [{item.get('subject', '')}] {item.get('name', '')}：当前记忆保留率 {item.get('current_retention', 0)}%，"
                    f"状态「{format_status_cn_zyh(str(item.get('status', '')))}」，下次复习日 {item.get('next_review_date') or '-'}"
                ),
                size_pt=10,
            )
    else:
        p = doc.add_paragraph()
        style_run_zyh(p.add_run("当前全站无高危遗忘或逾期复习知识点。"), size_pt=10)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
