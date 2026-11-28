# -*- coding: utf-8 -*-
"""
契约对齐的模拟数据提供层（阶段二前端先行使用）。
所有字段名、枚举值与《李政后端模块开发任务书与接口规范》中的 4 张表保持严格一致，
后续阶段三、四直接无缝切换为 core/ 模块真实返回数据。
"""

from datetime import date, timedelta
import math
from typing import Any


def get_demo_subjects_zyh() -> list[str]:
    """返回系统预置的计算机学习学科列表。"""
    return ["Python核心", "数据结构", "MySQL数据库"]


def get_mock_nodes_zyh(subject: str) -> list[dict[str, Any]]:
    """根据学科名称返回符合 knowledge_nodes 表结构的模拟知识点列表。"""
    today = date.today()
    d_str = lambda offset: (today + timedelta(days=offset)).isoformat()

    presets: dict[str, list[dict[str, Any]]] = {
        "Python核心": [
            {
                "id": 101,
                "subject": "Python核心",
                "name": "变量与流程控制",
                "description": "掌握基本数据类型、条件分支与循环结构。",
                "prerequisites": [],
                "estimated_hours": 1.5,
                "difficulty": 1,
                "status": "mastered",
                "ef": 2.7,
                "interval_days": 12,
                "repetitions": 3,
                "last_score": 0.95,
                "last_reviewed_at": d_str(-4),
                "next_review_date": d_str(8),
            },
            {
                "id": 102,
                "subject": "Python核心",
                "name": "组合数据类型与推导式",
                "description": "列表、字典、集合、元组及其高效推导式应用。",
                "prerequisites": ["变量与流程控制"],
                "estimated_hours": 2.0,
                "difficulty": 2,
                "status": "mastered",
                "ef": 2.6,
                "interval_days": 9,
                "repetitions": 2,
                "last_score": 0.90,
                "last_reviewed_at": d_str(-3),
                "next_review_date": d_str(6),
            },
            {
                "id": 103,
                "subject": "Python核心",
                "name": "函数作用域与装饰器",
                "description": "理解闭包、LEGB 作用域及常用装饰器写法。",
                "prerequisites": ["组合数据类型与推导式"],
                "estimated_hours": 2.5,
                "difficulty": 3,
                "status": "weak",
                "ef": 1.7,
                "interval_days": 1,
                "repetitions": 0,
                "last_score": 0.45,
                "last_reviewed_at": d_str(-2),
                "next_review_date": d_str(-1),
            },
            {
                "id": 104,
                "subject": "Python核心",
                "name": "面向对象与魔术方法",
                "description": "类、继承、多态及 __init__ 等常用魔术方法。",
                "prerequisites": ["函数作用域与装饰器"],
                "estimated_hours": 3.0,
                "difficulty": 4,
                "status": "learning",
                "ef": 2.3,
                "interval_days": 3,
                "repetitions": 1,
                "last_score": 0.72,
                "last_reviewed_at": d_str(-3),
                "next_review_date": d_str(0),
            },
            {
                "id": 105,
                "subject": "Python核心",
                "name": "文件IO与异常处理",
                "description": "上下文管理器 with 与 try-except 自定义异常。",
                "prerequisites": ["面向对象与魔术方法"],
                "estimated_hours": 2.0,
                "difficulty": 3,
                "status": "pending",
                "ef": 2.5,
                "interval_days": 1,
                "repetitions": 0,
                "last_score": 0.0,
                "last_reviewed_at": "",
                "next_review_date": d_str(2),
            },
            {
                "id": 106,
                "subject": "Python核心",
                "name": "标准库与工程模块化",
                "description": "包结构拆分、datetime/json/sqlite3 综合实战。",
                "prerequisites": ["文件IO与异常处理"],
                "estimated_hours": 3.0,
                "difficulty": 4,
                "status": "pending",
                "ef": 2.5,
                "interval_days": 1,
                "repetitions": 0,
                "last_score": 0.0,
                "last_reviewed_at": "",
                "next_review_date": d_str(4),
            },
        ],
        "数据结构": [
            {
                "id": 201,
                "subject": "数据结构",
                "name": "时间与空间复杂度分析",
                "description": "大 O 记号与常见循环/递归复杂度推导。",
                "prerequisites": [],
                "estimated_hours": 1.5,
                "difficulty": 2,
                "status": "mastered",
                "ef": 2.6,
                "interval_days": 10,
                "repetitions": 2,
                "last_score": 0.88,
                "last_reviewed_at": d_str(-2),
                "next_review_date": d_str(8),
            },
            {
                "id": 202,
                "subject": "数据结构",
                "name": "链表、栈与队列",
                "description": "双指针、单调栈与循环队列的实现与应用。",
                "prerequisites": ["时间与空间复杂度分析"],
                "estimated_hours": 2.5,
                "difficulty": 3,
                "status": "learning",
                "ef": 2.4,
                "interval_days": 4,
                "repetitions": 1,
                "last_score": 0.75,
                "last_reviewed_at": d_str(-3),
                "next_review_date": d_str(1),
            },
            {
                "id": 203,
                "subject": "数据结构",
                "name": "递归与二叉树遍历",
                "description": "前中后序递归/迭代遍历及层序 BFS。",
                "prerequisites": ["链表、栈与队列"],
                "estimated_hours": 3.0,
                "difficulty": 4,
                "status": "weak",
                "ef": 1.6,
                "interval_days": 1,
                "repetitions": 0,
                "last_score": 0.40,
                "last_reviewed_at": d_str(-2),
                "next_review_date": d_str(-1),
            },
            {
                "id": 204,
                "subject": "数据结构",
                "name": "图论与拓扑排序",
                "description": "邻接表建模、Kahn 拓扑排序与最短路径基础。",
                "prerequisites": ["递归与二叉树遍历"],
                "estimated_hours": 3.5,
                "difficulty": 5,
                "status": "pending",
                "ef": 2.5,
                "interval_days": 1,
                "repetitions": 0,
                "last_score": 0.0,
                "last_reviewed_at": "",
                "next_review_date": d_str(3),
            },
        ],
        "MySQL数据库": [
            {
                "id": 301,
                "subject": "MySQL数据库",
                "name": "关系模型与 DDL 建表",
                "description": "主键、外键约束及三大范式设计。",
                "prerequisites": [],
                "estimated_hours": 1.5,
                "difficulty": 2,
                "status": "mastered",
                "ef": 2.7,
                "interval_days": 11,
                "repetitions": 3,
                "last_score": 0.92,
                "last_reviewed_at": d_str(-3),
                "next_review_date": d_str(8),
            },
            {
                "id": 302,
                "subject": "MySQL数据库",
                "name": "多表联查与聚合统计",
                "description": "JOIN、GROUP BY、子查询与窗口函数。",
                "prerequisites": ["关系模型与 DDL 建表"],
                "estimated_hours": 2.5,
                "difficulty": 3,
                "status": "learning",
                "ef": 2.3,
                "interval_days": 3,
                "repetitions": 1,
                "last_score": 0.78,
                "last_reviewed_at": d_str(-2),
                "next_review_date": d_str(1),
            },
            {
                "id": 303,
                "subject": "MySQL数据库",
                "name": "B+Tree 索引与慢查询优化",
                "description": "聚簇索引、最左前缀原则与 EXPLAIN 分析。",
                "prerequisites": ["多表联查与聚合统计"],
                "estimated_hours": 3.0,
                "difficulty": 4,
                "status": "weak",
                "ef": 1.8,
                "interval_days": 1,
                "repetitions": 0,
                "last_score": 0.50,
                "last_reviewed_at": d_str(-1),
                "next_review_date": d_str(0),
            },
            {
                "id": 304,
                "subject": "MySQL数据库",
                "name": "事务 ACID 与锁机制",
                "description": "隔离级别、MVCC 原理与死锁排查。",
                "prerequisites": ["B+Tree 索引与慢查询优化"],
                "estimated_hours": 3.0,
                "difficulty": 5,
                "status": "pending",
                "ef": 2.5,
                "interval_days": 1,
                "repetitions": 0,
                "last_score": 0.0,
                "last_reviewed_at": "",
                "next_review_date": d_str(4),
            },
        ],
    }
    return [dict(item) for item in presets.get(subject, presets["Python核心"])]


def get_mock_resources_zyh(
    subject: str = "", status: str = "", keyword: str = ""
) -> list[dict[str, Any]]:
    """返回符合 resources 表结构的模拟多源学习资源，支持基础筛选。"""
    today_str = date.today().isoformat()
    all_items: list[dict[str, Any]] = [
        {
            "id": 1,
            "title": "Python-100-Days（中文入门到进阶全指南）",
            "url": "https://github.com/jackfrued/Python-100-Days",
            "source": "github",
            "subject": "Python核心",
            "description": "面向中文初学者的百天 Python 路线，涵盖语法、装饰器、面向对象与工程实战。",
            "stars": 158000,
            "language": "Python",
            "difficulty": "beginner",
            "tags": ["tutorial", "beginner", "中文图解"],
            "quality_score": 96.8,
            "status": "learning",
            "notes": "重点复习第 7~10 天的函数闭包与面向对象章节。",
            "updated_at": today_str,
        },
        {
            "id": 2,
            "title": "awesome-python（Python 高质量工程库大全）",
            "url": "https://github.com/vinta/awesome-python",
            "source": "github",
            "subject": "Python核心",
            "description": "按领域整理最全的 Python 开源框架、标准库增强与实战参考清单。",
            "stars": 224000,
            "language": "Python",
            "difficulty": "advanced",
            "tags": ["awesome", "project", "practice"],
            "quality_score": 94.2,
            "status": "todo",
            "notes": "",
            "updated_at": today_str,
        },
        {
            "id": 3,
            "title": "hello-algo（动画图解数据结构与算法）",
            "url": "https://github.com/krahets/hello-algo",
            "source": "github",
            "subject": "数据结构",
            "description": "动画图解、一键可运行的 Python/C++/Java 数据结构与算法开源教材。",
            "stars": 98500,
            "language": "Python",
            "difficulty": "beginner",
            "tags": ["tutorial", "beginner", "中文图解"],
            "quality_score": 97.5,
            "status": "learning",
            "notes": "二叉树递归图解特别直观，适合配合刷题补弱。",
            "updated_at": today_str,
        },
        {
            "id": 4,
            "title": "SQLBolt & MySQL 索引实战精选笔记",
            "url": "https://sqlbolt.com/",
            "source": "curated",
            "subject": "MySQL数据库",
            "description": "交互式 SQL 练习与 B+Tree 索引执行计划速查手册。",
            "stars": 0,
            "language": "SQL",
            "difficulty": "intermediate",
            "tags": ["guide", "practice", "SQL"],
            "quality_score": 91.0,
            "status": "done",
            "notes": "已完成基础 JOIN 练习，待强化慢查询优化。",
            "updated_at": today_str,
        },
        {
            "id": 5,
            "title": "本地课件摘录：函数作用域与装饰器易错点整理",
            "url": "local://notes/python_decorator_summary.md",
            "source": "local_note",
            "subject": "Python核心",
            "description": "课堂实验总结：functools.wraps 保留元信息与多层装饰器执行顺序。",
            "stars": 0,
            "language": "Markdown",
            "difficulty": "beginner",
            "tags": ["tutorial", "local_note", "考点"],
            "quality_score": 89.5,
            "status": "todo",
            "notes": "测验失分点集中在这里，需结合 SM-2 曲线重点回看。",
            "updated_at": today_str,
        },
    ]

    filtered: list[dict[str, Any]] = []
    kw = keyword.strip().lower()
    for item in all_items:
        if subject and item["subject"] != subject:
            continue
        if status and item["status"] != status:
            continue
        if kw:
            haystack = f"{item['title']} {item['description']} {' '.join(item['tags'])}".lower()
            if kw not in haystack:
                continue
        filtered.append(dict(item))
    return filtered


def get_mock_plan_zyh(subject: str, daily_hours: float = 2.0) -> list[dict[str, Any]]:
    """根据学科与每日学时生成符合 daily_tasks 表结构的模拟动态日程。"""
    nodes = get_mock_nodes_zyh(subject)
    today = date.today()
    tasks: list[dict[str, Any]] = []
    day_offset = 0
    used_today = 0.0
    task_id = 1

    # 优先排序：weak 补弱 -> learning 到期复习 -> pending 新学
    ordered = sorted(
        nodes,
        key=lambda n: (
            0 if n["status"] == "weak" else (1 if n["status"] == "learning" else (2 if n["status"] == "pending" else 3))
        ),
    )

    for node in ordered:
        if node["status"] == "mastered":
            continue
        if node["status"] == "weak":
            t_type = "remedial"
            prio = 1
            hrs = min(1.5, max(0.5, daily_hours))
            reason = f"自测正确率 {int(node['last_score'] * 100)}%（<60%），触发卡壳补弱并暂停后续高阶章节"
        elif node["status"] == "learning":
            t_type = "review"
            prio = 1
            hrs = min(1.0, max(0.5, daily_hours))
            reason = f"遗忘曲线临近 70% 警戒线（当前间隔 {node['interval_days']} 天），优先巩固防遗忘"
        else:
            t_type = "learn"
            prio = 2
            hrs = min(float(node["estimated_hours"]), max(0.5, daily_hours))
            reason = "按前置依赖拓扑顺序排程新学"

        if used_today + hrs > daily_hours and used_today > 0:
            day_offset += 1
            used_today = 0.0

        tasks.append(
            {
                "id": task_id,
                "subject": subject,
                "node_id": node["id"],
                "node_name": node["name"],
                "plan_date": (today + timedelta(days=day_offset)).isoformat(),
                "task_type": t_type,
                "allocated_hours": round(hrs, 1),
                "priority": prio,
                "completed": 0,
                "reason": reason,
            }
        )
        used_today += hrs
        task_id += 1

    return tasks


def get_mock_retention_curve_zyh(
    ef: float, interval_days: int, days_ahead: int = 14
) -> list[dict[str, float]]:
    """模拟改进 SM-2 指数记忆衰减曲线点位，格式与 calc_retention_curve_lz 一致。"""
    stability = max(1.5, float(interval_days) * (float(ef) / 2.2) * 1.45)
    points: list[dict[str, float]] = []
    for day in range(days_ahead + 1):
        retention = 100.0 * math.exp(-day / stability)
        points.append({"day": day, "retention": round(retention, 1)})
    return points


def get_mock_quiz_history_zyh(subject: str = "") -> list[dict[str, Any]]:
    """返回符合 quiz_records 契约的模拟测验与错题记录。"""
    today = date.today()
    records: list[dict[str, Any]] = [
        {
            "id": 1,
            "subject": "Python核心",
            "node_id": 103,
            "node_name": "函数作用域与装饰器",
            "score_rate": 0.45,
            "total_questions": 4,
            "correct_count": 2,
            "wrong_details": [
                {
                    "question": "未加 @functools.wraps(func) 时，被装饰函数的 __name__ 属性会变成什么？",
                    "your_answer": "保持原函数名",
                    "correct_answer": "变成内层 wrapper 函数名",
                    "explanation": "functools.wraps 会将原函数的元信息复制到 wrapper 上。",
                },
                {
                    "question": "内层函数修改外层嵌套作用域变量应使用哪个关键字？",
                    "your_answer": "global",
                    "correct_answer": "nonlocal",
                    "explanation": "global 修改模块级全局变量，nonlocal 修改外层闭包变量。",
                },
            ],
            "created_at": (today - timedelta(days=2)).isoformat() + " 20:15",
        },
        {
            "id": 2,
            "subject": "数据结构",
            "node_id": 203,
            "node_name": "递归与二叉树遍历",
            "score_rate": 0.40,
            "total_questions": 5,
            "correct_count": 2,
            "wrong_details": [
                {
                    "question": "二叉树的层序遍历通常借助哪种辅助数据结构？",
                    "your_answer": "栈 (Stack)",
                    "correct_answer": "队列 (Queue)",
                    "explanation": "广度优先层序遍历依赖先进先出的队列维护当前层节点。",
                }
            ],
            "created_at": (today - timedelta(days=2)).isoformat() + " 21:40",
        },
        {
            "id": 3,
            "subject": "MySQL数据库",
            "node_id": 303,
            "node_name": "B+Tree 索引与慢查询优化",
            "score_rate": 0.50,
            "total_questions": 4,
            "correct_count": 2,
            "wrong_details": [
                {
                    "question": "联合索引 (a, b, c) 在查询条件 WHERE b = 2 AND c = 3 时能否命中索引？",
                    "your_answer": "可以完整命中",
                    "correct_answer": "无法按最左前缀命中索引（或仅能索引全扫描）",
                    "explanation": "联合索引需从最左列 a 开始匹配，跳过 a 会破坏有序前缀。",
                }
            ],
            "created_at": (today - timedelta(days=1)).isoformat() + " 19:30",
        },
    ]
    if not subject:
        return records
    return [r for r in records if r["subject"] == subject]


def get_mock_sample_questions_zyh(node_name: str) -> list[dict[str, Any]]:
    """为阶段二界面交互演示生成指定知识点的 3 道模拟选择题。"""
    return [
        {
            "id": 1,
            "question": f"【{node_name}】在工程实践中，判断当前阶段是否真正掌握该知识点的核心标准是？",
            "options": [
                "A. 能脱离提示独立解释核心原理并写出无异常的代码实现",
                "B. 只背诵概念定义但未做过任何代码调试",
                "C. 收藏了 10 个高星仓库但从未运行",
                "D. 跳过前置基础直接写复杂框架",
            ],
            "answer": "A. 能脱离提示独立解释核心原理并写出无异常的代码实现",
            "explanation": "工科学习强调原理理解与动手验证相结合，能独立编码并解释边界条件才算掌握。",
        },
        {
            "id": 2,
            "question": f"当【{node_name}】阶段自测正确率低于 60% 时，本系统的动态规划器会采取什么动作？",
            "options": [
                "A. 忽略本次错误继续推进高阶章节",
                "B. 重置 SM-2 间隔为 1 天，暂停后续依赖章节并在次日插入补弱任务",
                "C. 直接清空所有历史学习记录",
                "D. 把复习间隔拉长到 30 天",
            ],
            "answer": "B. 重置 SM-2 间隔为 1 天，暂停后续依赖章节并在次日插入补弱任务",
            "explanation": "卡壳补弱机制会防止在前置薄弱的情况下盲目跳学高阶内容。",
        },
        {
            "id": 3,
            "question": f"针对【{node_name}】做巩固复习时，哪种资源推荐策略最合理？",
            "options": [
                "A. 无论掌握度高低只按发布时间倒序展示",
                "B. 薄弱期优先推送入门图解教程，精通期推送实战工程仓库",
                "C. 只推荐纯英文学术论文",
                "D. 断网时直接报错退出",
            ],
            "answer": "B. 薄弱期优先推送入门图解教程，精通期推送实战工程仓库",
            "explanation": "学情驱动推荐会根据掌握度动态调整 beginner 教程与 project 实战项目的权重。",
        },
    ]
