# -*- coding: utf-8 -*-
"""
真实学科本地题库与离线兜底数据提供层（赵殷昊维护）。
1. 内置覆盖 Python核心 / 数据结构 / MySQL / 计算机网络 / 操作系统 5 门核心课共 33 个知识点的 99 道工科专业单选题；
2. 当后端 SQLite 数据库尚未初始化或出现只读故障时，提供结构一致的演示兜底数据。
所有自定义函数严格以 _zyh 结尾。
"""

from datetime import date, timedelta
import math
from typing import Any


def get_demo_subjects_zyh() -> list[str]:
    """返回系统预置的计算机学习学科列表（与 core/database.py 种子学科保持一致）。"""
    return ["Python核心", "数据结构", "MySQL"]


def get_mock_nodes_zyh(subject: str) -> list[dict[str, Any]]:
    """当 SQLite 不可用时，返回指定学科的演示知识点图谱列表。"""
    today = date.today()
    subjects_map = {
        "Python核心": ["变量与类型", "条件与循环", "函数基础", "组合数据类型", "文件与异常", "类与对象", "模块与包"],
        "数据结构": ["复杂度分析", "数组与链表", "栈与队列", "递归基础", "树与二叉树", "图与遍历", "排序与查找"],
        "MySQL": ["关系数据库基础", "建库与建表", "基础查询", "多表关联", "聚合与子查询", "索引与优化", "事务与隔离"],
    }
    names = subjects_map.get(subject, subjects_map["Python核心"])
    nodes: list[dict[str, Any]] = []
    for idx, name in enumerate(names):
        status = ["mastered", "weak", "learning", "pending"][min(idx, 3)]
        nodes.append(
            {
                "id": 100 + idx,
                "subject": subject,
                "name": name,
                "description": f"{subject}：掌握{name}核心概念并完成代码实践。",
                "prerequisites": [names[idx - 1]] if idx > 0 else [],
                "estimated_hours": round(1.0 + idx * 0.25, 2),
                "difficulty": min(5, idx + 1),
                "status": status,
                "ef": 2.6 if idx == 0 else (1.8 if idx == 1 else 2.5),
                "interval_days": 6 if idx == 0 else 1,
                "repetitions": 2 if idx == 0 else (1 if idx == 2 else 0),
                "last_score": [0.9, 0.4, 0.7, 0.0][min(idx, 3)],
                "last_reviewed_at": (today - timedelta(days=2)).isoformat() if idx < 3 else "",
                "next_review_date": (today + timedelta(days=4 if idx == 0 else -1)).isoformat() if idx < 3 else "",
            }
        )
    return nodes


def get_mock_resources_zyh(
    subject: str = "", status: str = "", keyword: str = ""
) -> list[dict[str, Any]]:
    """当 SQLite 不可用时，返回少量离线精选学习资源。"""
    items = [
        {
            "id": 1,
            "title": "Python 官方中文教程",
            "url": "https://docs.python.org/zh-cn/3/tutorial/",
            "source": "curated",
            "subject": "Python核心",
            "description": "Python 语法、函数、模块和类的官方中文学习入口。",
            "stars": 0,
            "language": "中文",
            "difficulty": "beginner",
            "tags": ["tutorial", "guide", "官方文档"],
            "quality_score": 96.0,
            "status": "todo",
            "notes": "",
            "updated_at": date.today().isoformat(),
        },
        {
            "id": 2,
            "title": "Hello 算法（开源图解数据结构）",
            "url": "https://github.com/krahets/hello-algo",
            "source": "github",
            "subject": "数据结构",
            "description": "动画图解、一键运行的数据结构与算法入门教程。",
            "stars": 100000,
            "language": "Python",
            "difficulty": "beginner",
            "tags": ["tutorial", "algorithms", "project"],
            "quality_score": 95.0,
            "status": "learning",
            "notes": "",
            "updated_at": date.today().isoformat(),
        },
        {
            "id": 3,
            "title": "MySQL 8.0 官方参考手册",
            "url": "https://dev.mysql.com/doc/refman/8.0/en/",
            "source": "curated",
            "subject": "MySQL",
            "description": "权威涵盖 SQL 查询、索引优化与 InnoDB 事务隔离。",
            "stars": 0,
            "language": "English",
            "difficulty": "intermediate",
            "tags": ["reference", "官方文档"],
            "quality_score": 93.0,
            "status": "todo",
            "notes": "",
            "updated_at": date.today().isoformat(),
        },
    ]
    kw = keyword.strip().lower()
    result = []
    for item in items:
        if subject and item["subject"] != subject:
            continue
        if status and item["status"] != status:
            continue
        if kw and kw not in f"{item['title']} {item['description']}".lower():
            continue
        result.append(dict(item))
    return result


def get_mock_plan_zyh(subject: str, daily_hours: float = 2.0) -> list[dict[str, Any]]:
    """当后端规划模块不可用时，按每日学时生成简化演示日程。"""
    nodes = get_mock_nodes_zyh(subject)
    today = date.today()
    budget = max(0.5, float(daily_hours))
    tasks: list[dict[str, Any]] = []
    day_offset = 0
    used_today = 0.0
    for idx, node in enumerate(nodes, start=1):
        if node["status"] == "mastered":
            continue
        hours = float(node["estimated_hours"])
        if used_today + hours > budget and used_today > 0:
            day_offset += 1
            used_today = 0.0
        t_type = "remedial" if node["status"] == "weak" else "learn"
        tasks.append(
            {
                "id": 500 + idx,
                "subject": subject,
                "node_id": node["id"],
                "node_name": node["name"],
                "plan_date": (today + timedelta(days=day_offset)).isoformat(),
                "task_type": t_type,
                "allocated_hours": min(hours, budget),
                "priority": 1 if t_type == "remedial" else 2,
                "completed": 0,
                "reason": "离线兜底排程",
            }
        )
        used_today += min(hours, budget)
    return tasks


def get_mock_retention_curve_zyh(
    ef: float, interval_days: int, days_ahead: int = 14
) -> list[dict[str, float]]:
    """本地兜底指数记忆衰减曲线计算，公式与 core/forgetting.py 保持一致。"""
    stability = max(1.3, float(ef)) * max(1, int(interval_days))
    return [
        {"day": d, "retention": round(100.0 * math.exp(-d / stability), 2)}
        for d in range(int(days_ahead) + 1)
    ]


def get_mock_quiz_history_zyh(subject: str = "") -> list[dict[str, Any]]:
    """当 SQLite 不可用时，返回一条离线演示测验记录。"""
    nodes = get_mock_nodes_zyh(subject or "Python核心")
    return [
        {
            "id": 1,
            "node_id": nodes[1]["id"],
            "node_name": nodes[1]["name"],
            "score_rate": 0.4,
            "total_questions": 5,
            "correct_count": 2,
            "wrong_details": [
                {
                    "question": f"{nodes[1]['name']} 基础概念回顾",
                    "your_answer": "C. 演示作答",
                    "correct_answer": "B. 参考教材解析",
                    "explanation": "离线兜底历史样例，连接数据库后显示真实作答记录。",
                }
            ],
            "created_at": f"{date.today().isoformat()}T09:00:00",
        }
    ]


def get_node_question_bank_zyh() -> dict[str, list[dict[str, Any]]]:
    """返回覆盖 Python核心 / 数据结构 / MySQL / 计算机网络 / 操作系统 共 33 个核心知识点的 99 道专业单选题库。"""
    return {
        # ================= Python核心 (7 个节点) =================
        "变量与类型": [
            {
                "question": "在 Python 中，表达式 `type(True)` 与 `isinstance(True, int)` 的结果分别是？",
                "options": [
                    "A. int 与 False",
                    "B. bool 与 False",
                    "C. bool 与 True",
                    "D. str 与 True",
                ],
                "answer": "C. bool 与 True",
                "explanation": "Python 中 bool 是 int 的子类，True == 1、False == 0，因此 type(True) 为 bool 且 isinstance(True, int) 为 True。",
            },
            {
                "question": "以下哪组 Python 内置数据类型全部属于不可变（immutable）对象？",
                "options": [
                    "A. int、str、tuple",
                    "B. list、tuple、str",
                    "C. dict、set、int",
                    "D. tuple、list、float",
                ],
                "answer": "A. int、str、tuple",
                "explanation": "int、float、str、tuple 均不可原地修改；list、dict、set 属于可变对象。",
            },
            {
                "question": "在 Python 3 中，表达式 `7 // 2` 与 `-7 // 2` 的计算结果分别是？",
                "options": [
                    "A. 3 与 -3",
                    "B. 3.5 与 -3.5",
                    "C. 4 与 -4",
                    "D. 3 与 -4",
                ],
                "answer": "D. 3 与 -4",
                "explanation": "Python 的整除运算符 `//` 采用向下取整（floor division），-3.5 向下取整为 -4。",
            },
        ],
        "条件与循环": [
            {
                "question": "在 Python 的 `for ... else:` 结构中，`else` 分支会在什么情况下执行？",
                "options": [
                    "A. 循环体内触发了 break 时执行",
                    "B. 循环正常结束且未执行 break 时执行",
                    "C. 循环体一次都没有执行时才执行",
                    "D. 仅当循环体内抛出异常时执行",
                ],
                "answer": "B. 循环正常结束且未执行 break 时执行",
                "explanation": "for/while 的 else 子句只有在循环自然耗尽而未被 break 中断时才会运行，常用于查找未命中场景。",
            },
            {
                "question": "在循环中执行 `continue` 语句会产生什么效果？",
                "options": [
                    "A. 立即终止整个循环并跳出",
                    "B. 退出当前函数并返回 None",
                    "C. 跳过本次循环剩余语句，直接进入下一轮迭代",
                    "D. 重新从循环的第一个元素开始遍历",
                ],
                "answer": "C. 跳过本次循环剩余语句，直接进入下一轮迭代",
                "explanation": "continue 仅结束当前这一轮迭代并检查下一轮循环条件，不会跳出整个循环。",
            },
            {
                "question": "以下哪个值在 Python 条件判断 `if x:` 中会被判定为 True？",
                "options": [
                    "A. 空列表 []",
                    "B. 数字 0.0",
                    "C. 空字符串 ''",
                    "D. 仅含一个空格的字符串 ' '",
                ],
                "answer": "D. 仅含一个空格的字符串 ' '",
                "explanation": "非空字符串（包含空白字符）长度为 1，其布尔值为 True；空容器与数值 0 均为 False。",
            },
        ],
        "函数基础": [
            {
                "question": "为什么 Python 中不建议将可变对象（如 `def f(a=[])`）作为函数默认参数？",
                "options": [
                    "A. 默认参数在函数定义时只求值一次，多次调用会共享同一个列表对象",
                    "B. Python 语法直接禁止列表作为默认参数",
                    "C. 默认参数会在每次调用时清空全局变量",
                    "D. 会导致函数无法使用 return 返回值",
                ],
                "answer": "A. 默认参数在函数定义时只求值一次，多次调用会共享同一个列表对象",
                "explanation": "默认参数绑定在函数对象的 __defaults__ 上，应改用 `a=None` 并在函数体内初始化新列表。",
            },
            {
                "question": "在 Python 函数定义 `def demo(*args, **kwargs):` 中，`args` 和 `kwargs` 在函数内分别是什么类型？",
                "options": [
                    "A. list 和 tuple",
                    "B. tuple 和 dict",
                    "C. dict 和 list",
                    "D. set 和 dict",
                ],
                "answer": "B. tuple 和 dict",
                "explanation": "`*args` 收集多余的位置参数为元组（tuple），`**kwargs` 收集多余的关键字参数为字典（dict）。",
            },
            {
                "question": "Python 变量查找遵循 LEGB 规则，其由内到外的正确顺序是？",
                "options": [
                    "A. Local → Global → Enclosing → Built-in",
                    "B. Global → Local → Enclosing → Built-in",
                    "C. Local → Enclosing → Global → Built-in",
                    "D. Built-in → Global → Enclosing → Local",
                ],
                "answer": "C. Local → Enclosing → Global → Built-in",
                "explanation": "LEGB 依次查找局部作用域、外层嵌套闭包作用域、模块全局作用域和内置作用域。",
            },
        ],
        "组合数据类型": [
            {
                "question": "在 Python 中，判断元素 `x in container` 时，平均时间复杂度为 O(1) 的组合数据类型是？",
                "options": [
                    "A. list 和 tuple",
                    "B. str 和 list",
                    "C. tuple 和 str",
                    "D. set 和 dict（按键查找）",
                ],
                "answer": "D. set 和 dict（按键查找）",
                "explanation": "set 和 dict 底层基于哈希表实现，成员检测平均时间复杂度为 O(1)，而 list/tuple 需线性扫描 O(n)。",
            },
            {
                "question": "以下哪项可以合法地作为 Python 字典（dict）的键（key）？",
                "options": [
                    "A. 仅含不可变元素的元组 `(1, 'a')`",
                    "B. 列表 `[1, 2]`",
                    "C. 集合 `{1, 2}`",
                    "D. 包含列表的元组 `(1, [2, 3])`",
                ],
                "answer": "A. 仅含不可变元素的元组 `(1, 'a')`",
                "explanation": "字典键必须可哈希（hashable）。元组只有当其所有内部元素也都不可变时才可哈希。",
            },
            {
                "question": "执行 `a = [1, 2, 3]; b = a[:]; b.append(4)` 后，`a` 的内容是？",
                "options": [
                    "A. [1, 2, 3, 4]",
                    "B. [1, 2, 3]",
                    "C. [4]",
                    "D. 抛出 TypeError",
                ],
                "answer": "B. [1, 2, 3]",
                "explanation": "切片 `a[:]` 创建了一个新的浅拷贝列表对象，修改 b 顶层元素不会影响原列表 a。",
            },
        ],
        "文件与异常": [
            {
                "question": "使用 `with open('data.txt', 'r', encoding='utf-8') as f:` 相比手动 `open/close` 的核心优势是？",
                "options": [
                    "A. 可以直接把磁盘读写速度提升 10 倍",
                    "B. 无需指定文件编码即可兼容任意二进制文件",
                    "C. 即使代码块内发生异常，离开 with 块时也会自动关闭文件句柄",
                    "D. 会自动捕获并忽略所有运行时异常",
                ],
                "answer": "C. 即使代码块内发生异常，离开 with 块时也会自动关闭文件句柄",
                "explanation": "上下文管理器协议（__enter__/__exit__）保证资源在正常退出或异常退出时都能被可靠释放。",
            },
            {
                "question": "在 `try ... except ... else ... finally` 结构中，`finally` 块何时执行？",
                "options": [
                    "A. 仅当发生异常时执行",
                    "B. 仅当未发生异常时执行",
                    "C. 仅当 except 未匹配异常时执行",
                    "D. 无论是否发生异常、是否被捕获，总会执行",
                ],
                "answer": "D. 无论是否发生异常、是否被捕获，总会执行",
                "explanation": "finally 通常用于释放锁、数据库连接等清理操作，无论 try 是否正常结束都会执行。",
            },
            {
                "question": "以 `'w'` 模式打开一个已存在的文本文件会立刻发生什么？",
                "options": [
                    "A. 清空原文件内容并从文件开头重新写入",
                    "B. 在原文件末尾追加写入",
                    "C. 抛出 FileExistsError 异常",
                    "D. 仅允许读取不允许写入",
                ],
                "answer": "A. 清空原文件内容并从文件开头重新写入",
                "explanation": "'w' 模式会截断（清空）已有文件；追加写入应使用 'a'，独占新建应使用 'x'。",
            },
        ],
        "类与对象": [
            {
                "question": "在 Python 类中定义实例方法时，第一个形参习惯写作 `self`，它代表什么？",
                "options": [
                    "A. 类对象本身（等同于 cls）",
                    "B. 当前调用该方法的具体实例对象",
                    "C. 当前所在的 Python 模块",
                    "D. 父类的构造函数",
                ],
                "answer": "B. 当前调用该方法的具体实例对象",
                "explanation": "通过实例调用方法时，Python 会自动将该实例作为第一个参数绑定到 self。",
            },
            {
                "question": "关于 Python 类的 `__init__` 方法，以下说法正确的是？",
                "options": [
                    "A. 负责向操作系统申请对象内存空间并返回新实例",
                    "B. 必须显式 return self 否则对象创建失败",
                    "C. 在实例创建后自动调用以初始化实例属性，且应返回 None",
                    "D. 只能在父类中定义，子类不能重写",
                ],
                "answer": "C. 在实例创建后自动调用以初始化实例属性，且应返回 None",
                "explanation": "`__new__` 负责创建实例对象，`__init__` 负责初始化实例属性并要求返回 None。",
            },
            {
                "question": "在子类重写父类方法后，若希望复用父类同名方法的实现，最标准的做法是？",
                "options": [
                    "A. 使用 `self.method()` 递归调用",
                    "B. 使用 `object.method(self)`",
                    "C. 删除子类方法",
                    "D. 使用 `super().method()` 按 MRO 顺序调用",
                ],
                "answer": "D. 使用 `super().method()` 按 MRO 顺序调用",
                "explanation": "`super()` 依据 C3 线性化方法解析顺序（MRO）安全委派父类方法，避免多继承重复调用。",
            },
        ],
        "模块与包": [
            {
                "question": "在 Python 脚本中常写 `if __name__ == '__main__':`，它的主要作用是？",
                "options": [
                    "A. 让入口代码仅在脚本被直接运行时执行，被其他模块 import 时不执行",
                    "B. 声明一个名为 main 的全局类",
                    "C. 提高模块被导入时的编译速度",
                    "D. 阻止该文件被其他脚本导入",
                ],
                "answer": "A. 让入口代码仅在脚本被直接运行时执行，被其他模块 import 时不执行",
                "explanation": "直接运行脚本时 `__name__` 为 `'__main__'`；被 import 时 `__name__` 为模块名。",
            },
            {
                "question": "导入模块时，Python 解释器按什么顺序查找模块路径？",
                "options": [
                    "A. 仅查找环境变量 PATH",
                    "B. 先查 sys.modules 缓存，再依次按 sys.path 中的路径查找",
                    "C. 随机遍历当前磁盘所有目录",
                    "D. 仅查找项目根目录的 README 文件",
                ],
                "answer": "B. 先查 sys.modules 缓存，再依次按 sys.path 中的路径查找",
                "explanation": "Python 先命中已加载缓存 sys.modules，未命中时再沿 sys.path 搜索内置模块、当前目录与第三方库目录。",
            },
            {
                "question": "在工程项目中使用 `python -m venv .venv` 创建虚拟环境的目的是？",
                "options": [
                    "A. 将 Python 代码直接编译为 C++ 可执行文件",
                    "B. 替代 Git 进行版本控制",
                    "C. 隔离不同项目的第三方依赖包版本，避免全局环境冲突",
                    "D. 提升 CPU 主频",
                ],
                "answer": "C. 隔离不同项目的第三方依赖包版本，避免全局环境冲突",
                "explanation": "虚拟环境为每个项目维护独立的 site-packages，配合 requirements.txt 可保证跨机器复现。",
            },
        ],
        # ================= 数据结构 (7 个节点) =================
        "复杂度分析": [
            {
                "question": "以下时间复杂度按增长速度从低（最优）到高（最慢）排列正确的是？",
                "options": [
                    "A. O(1) < O(n) < O(log n) < O(n log n) < O(n²)",
                    "B. O(1) < O(log n) < O(n) < O(n log n) < O(n²)",
                    "C. O(log n) < O(1) < O(n) < O(n²) < O(n log n)",
                    "D. O(1) < O(log n) < O(n log n) < O(n) < O(n²)",
                ],
                "answer": "B. O(1) < O(log n) < O(n) < O(n log n) < O(n²)",
                "explanation": "当数据规模 n 趋于无穷大时，常数 < 对数 < 线性 < 线性对数 < 平方阶。",
            },
            {
                "question": "某段代码外层循环运行 n 次，内层循环每次将控制变量乘以 2 直至超过 n，其时间复杂度为？",
                "options": [
                    "A. O(n²)",
                    "B. O(n)",
                    "C. O(n log n)",
                    "D. O(log n)",
                ],
                "answer": "C. O(n log n)",
                "explanation": "内层倍增循环执行 O(log n) 次，外层执行 n 次，总体时间复杂度为 O(n log n)。",
            },
            {
                "question": "评估算法空间复杂度时，通常统计的是？",
                "options": [
                    "A. 源代码文件的磁盘字节数",
                    "B. 仅包含输入数组所占的固定内存",
                    "C. 编译后可执行文件的大小",
                    "D. 算法运行过程中临时开辟的辅助存储空间随输入规模 n 的增长阶",
                ],
                "answer": "D. 算法运行过程中临时开辟的辅助存储空间随输入规模 n 的增长阶",
                "explanation": "空间复杂度关注除输入本身外额外使用的辅助内存与递归调用栈空间。",
            },
        ],
        "数组与链表": [
            {
                "question": "与单链表相比，连续存储的顺序表（数组）在以下哪种操作上具有明显时间优势？",
                "options": [
                    "A. 按下标随机访问第 k 个元素，时间复杂度 O(1)",
                    "B. 在表头频繁插入和删除元素",
                    "C. 无需扩容即可无限动态增长",
                    "D. 已知前驱节点时在中间插入节点",
                ],
                "answer": "A. 按下标随机访问第 k 个元素，时间复杂度 O(1)",
                "explanation": "数组内存连续，可通过首地址 + k×元素大小直接寻址；单链表随机访问需 O(n) 遍历。",
            },
            {
                "question": "在单链表中，已知待插入位置的前驱节点指针 `prev`，在其后插入新节点 `node` 的时间复杂度是？",
                "options": [
                    "A. O(n)",
                    "B. O(1)",
                    "C. O(log n)",
                    "D. O(n²)",
                ],
                "answer": "B. O(1)",
                "explanation": "只需修改 `node.next = prev.next` 和 `prev.next = node` 两条指针，无需搬移元素。",
            },
            {
                "question": "判断一个单链表是否存在环，空间复杂度为 O(1) 的经典算法是？",
                "options": [
                    "A. 用哈希表存储全部访问过的节点",
                    "B. 将链表复制到数组再排序",
                    "C. Floyd 快慢双指针（快指针每次走 2 步，慢指针每次走 1 步）",
                    "D. 对链表做二分查找",
                ],
                "answer": "C. Floyd 快慢双指针（快指针每次走 2 步，慢指针每次走 1 步）",
                "explanation": "若链表有环，快慢指针必在环内相遇，且仅占用常数级额外指针空间。",
            },
        ],
        "栈与队列": [
            {
                "question": "栈（Stack）与队列（Queue）的核心数据进出原则分别是？",
                "options": [
                    "A. 栈先进先出（FIFO），队列后进先出（LIFO）",
                    "B. 两者均为先进先出（FIFO）",
                    "C. 两者均支持任意位置 O(1) 删除",
                    "D. 栈后进先出（LIFO），队列先进先出（FIFO）",
                ],
                "answer": "D. 栈后进先出（LIFO），队列先进先出（FIFO）",
                "explanation": "栈仅在栈顶入栈/出栈（LIFO），队列在队尾入队、队头出队（FIFO）。",
            },
            {
                "question": "以下哪种典型场景最适合用栈（Stack）来求解？",
                "options": [
                    "A. 括号匹配校验与函数调用栈管理",
                    "B. 图的广度优先搜索（BFS）",
                    "C. 操作系统打印机按提交顺序排队打印",
                    "D. 二叉树的层序遍历",
                ],
                "answer": "A. 括号匹配校验与函数调用栈管理",
                "explanation": "括号嵌套满足“最近左括号最先匹配”的 LIFO 特性；BFS 与层序遍历则使用队列。",
            },
            {
                "question": "在 Python 中实现高性能队列，为什么推荐使用 `collections.deque` 而不是 `list.pop(0)`？",
                "options": [
                    "A. list 无法存储整数以外的对象",
                    "B. deque 队头出队 `popleft()` 为 O(1)，而 `list.pop(0)` 需移动后续所有元素为 O(n)",
                    "C. deque 支持通过下标 O(1) 随机修改任意元素",
                    "D. list 不能进行 append 操作",
                ],
                "answer": "B. deque 队头出队 `popleft()` 为 O(1)，而 `list.pop(0)` 需移动后续所有元素为 O(n)",
                "explanation": "deque 底层为双向链表块结构，两端增删均为 O(1)。",
            },
        ],
        "递归基础": [
            {
                "question": "编写一个能够正常终止的递归函数，必须具备的两个核心要素是？",
                "options": [
                    "A. 全局变量与死循环",
                    "B. 至少两个 for 循环",
                    "C. 明确的递归终止条件（基准情形）与不断向终止条件收敛的递推关系",
                    "D. 必须使用多线程并发调用",
                ],
                "answer": "C. 明确的递归终止条件（基准情形）与不断向终止条件收敛的递推关系",
                "explanation": "缺少基准情形或问题规模未收敛会导致无限递归并触发 RecursionError（栈溢出）。",
            },
            {
                "question": "朴素递归计算斐波那契数列 `fib(n) = fib(n-1) + fib(n-2)` 效率极低的主要原因是？",
                "options": [
                    "A. 存在大量重复子问题计算，时间复杂度高达指数级 O(2ⁿ)",
                    "B. 每次加法运算耗时 O(n)",
                    "C. Python 不支持整数相加",
                    "D. 递归只能计算偶数项",
                ],
                "answer": "A. 存在大量重复子问题计算，时间复杂度高达指数级 O(2ⁿ)",
                "explanation": "引入记忆化缓存（如 `@lru_cache`）或改为迭代递推可将时间复杂度降至 O(n)。",
            },
            {
                "question": "深度为 h 的递归调用过程，即使每层仅使用常数个局部变量，其空间复杂度一般为？",
                "options": [
                    "A. O(1)",
                    "B. O(log h)",
                    "C. O(h²)",
                    "D. O(h)（来自系统函数调用栈帧开销）",
                ],
                "answer": "D. O(h)（来自系统函数调用栈帧开销）",
                "explanation": "每一层尚未返回的递归调用都需在调用栈上保存栈帧，因此空间复杂度与最大递归深度成正比。",
            },
        ],
        "树与二叉树": [
            {
                "question": "对一棵二叉搜索树（BST）进行哪种遍历，可以得到严格递增有序的节点序列？",
                "options": [
                    "A. 前序遍历（根-左-右）",
                    "B. 中序遍历（左-根-右）",
                    "C. 后序遍历（左-右-根）",
                    "D. 层序遍历",
                ],
                "answer": "B. 中序遍历（左-根-右）",
                "explanation": "BST 满足左子树全部小于根、右子树全部大于根，故中序遍历天然输出有序序列。",
            },
            {
                "question": "一棵包含 n 个节点的二叉树，在最坏情况（退化为单支链）和平衡情况下的树高分别是？",
                "options": [
                    "A. O(log n) 与 O(1)",
                    "B. O(n²) 与 O(n)",
                    "C. O(n) 与 O(log n)",
                    "D. O(n) 与 O(n)",
                ],
                "answer": "C. O(n) 与 O(log n)",
                "explanation": "平衡二叉树（如 AVL、红黑树）通过旋转将高度维持在 O(log n)，防止退化为 O(n) 链表。",
            },
            {
                "question": "在任意一棵非空二叉树中，度为 0 的叶子节点数 $n_0$ 与度为 2 的节点数 $n_2$ 满足什么关系？",
                "options": [
                    "A. $n_0 = n_2$",
                    "B. $n_0 = 2n_2$",
                    "C. $n_0 = n_2 - 1$",
                    "D. $n_0 = n_2 + 1$",
                ],
                "answer": "D. $n_0 = n_2 + 1$",
                "explanation": "由节点总数 n = n0+n1+n2 且边数 n-1 = n1+2n2 消去 n1 可得 n0 = n2 + 1。",
            },
        ],
        "图与遍历": [
            {
                "question": "本系统知识点规划采用的 Kahn 拓扑排序算法，适用于哪类图结构？",
                "options": [
                    "A. 有向无环图（DAG）",
                    "B. 任意带环无向图",
                    "C. 负权环图",
                    "D. 仅限完全二叉树",
                ],
                "answer": "A. 有向无环图（DAG）",
                "explanation": "拓扑排序不断移除入度为 0 的节点，只有有向无环图（DAG）才存在完整的线性拓扑序列。",
            },
            {
                "question": "在无权图中求解从起点到终点的最少边数最短路径，应优先选用哪种遍历算法？",
                "options": [
                    "A. 深度优先搜索（DFS）",
                    "B. 广度优先搜索（BFS）",
                    "C. 冒泡排序",
                    "D. 中序遍历",
                ],
                "answer": "B. 广度优先搜索（BFS）",
                "explanation": "BFS 按离起点的层数逐层扩展，首次到达目标节点时所经边数必然最少。",
            },
            {
                "question": "对于包含 V 个顶点、E 条边的稀疏图（E 远小于 V²），哪种存储表示更节省内存？",
                "options": [
                    "A. 邻接矩阵 O(V²)",
                    "B. 三维数组 O(V³)",
                    "C. 邻接表 O(V + E)",
                    "D. 满二叉树数组",
                ],
                "answer": "C. 邻接表 O(V + E)",
                "explanation": "邻接表只为实际存在的边分配空间，面对稀疏图时比 O(V²) 的邻接矩阵高效得多。",
            },
        ],
        "排序与查找": [
            {
                "question": "对长度为 n 的有序数组执行二分查找（Binary Search），其最坏时间复杂度是？",
                "options": [
                    "A. O(n)",
                    "B. O(n log n)",
                    "C. O(1)",
                    "D. O(log n)",
                ],
                "answer": "D. O(log n)",
                "explanation": "二分查找每次将搜索区间缩小一半，最多比较约 log₂(n) + 1 次即可确定结果。",
            },
            {
                "question": "以下排序算法中，平均时间复杂度为 O(n log n) 且属于稳定排序的是？",
                "options": [
                    "A. 归并排序（Merge Sort）",
                    "B. 快速排序（Quick Sort）",
                    "C. 堆排序（Heap Sort）",
                    "D. 选择排序（Selection Sort）",
                ],
                "answer": "A. 归并排序（Merge Sort）",
                "explanation": "归并排序在合并相等元素时保留左半区元素在前，因此稳定且最坏时间复杂度也为 O(n log n)。",
            },
            {
                "question": "Python 内置 `list.sort()` 与 `sorted()` 底层采用的 Timsort 算法具有什么特点？",
                "options": [
                    "A. 不稳定排序且最坏复杂度 O(n²)",
                    "B. 融合归并排序与插入排序，稳定且对部分有序数据可接近 O(n)",
                    "C. 仅能对纯整数列表排序",
                    "D. 必须依赖外部数据库完成排序",
                ],
                "answer": "B. 融合归并排序与插入排序，稳定且对部分有序数据可接近 O(n)",
                "explanation": "Timsort 识别数据中已有的有序片段（run）并归并，在工程实际数据上表现极佳且稳定。",
            },
        ],
        # ================= MySQL (7 个节点) =================
        "关系数据库基础": [
            {
                "question": "关系数据库中，主键（PRIMARY KEY）必须满足哪两项核心实体完整性约束？",
                "options": [
                    "A. 可以为空（NULL）且允许重复",
                    "B. 必须为字符串类型",
                    "C. 非空（NOT NULL）且值在表内唯一（UNIQUE）",
                    "D. 只能由单个整型列构成，不能使用复合主键",
                ],
                "answer": "C. 非空（NOT NULL）且值在表内唯一（UNIQUE）",
                "explanation": "实体完整性规定主键唯一标识每一行记录，既不可重复也不允许为 NULL。",
            },
            {
                "question": "数据库设计中，外键（FOREIGN KEY）主要用于保障哪类数据完整性？",
                "options": [
                    "A. 提高全表模糊查询速度",
                    "B. 加密磁盘上的数据文件",
                    "C. 自动压缩表体积",
                    "D. 参照完整性，防止子表出现指向不存在父记录的孤立数据",
                ],
                "answer": "D. 参照完整性，防止子表出现指向不存在父记录的孤立数据",
                "explanation": "外键约束子表列值必须存在于父表对应主键/唯一键中，确保关联数据一致。",
            },
            {
                "question": "关系数据库第三范式（3NF）的核心目标是消除？",
                "options": [
                    "A. 非主属性对主键的传递函数依赖，减少数据冗余与更新异常",
                    "B. 表中的所有索引",
                    "C. 表与表之间的关联关系",
                    "D. 主键自增特性",
                ],
                "answer": "A. 非主属性对主键的传递函数依赖，减少数据冗余与更新异常",
                "explanation": "满足 2NF 且不存在非主属性传递依赖于码的表符合 3NF。",
            },
        ],
        "建库与建表": [
            {
                "question": "在 MySQL 中存储包含中文及 Emoji 表情的文本字段时，推荐使用的字符集是？",
                "options": [
                    "A. latin1",
                    "B. utf8mb4",
                    "C. ascii",
                    "D. utf8（utf8mb3）",
                ],
                "answer": "B. utf8mb4",
                "explanation": "MySQL 历史上的 utf8 实际仅支持 3 字节字符，无法存 4 字节 Emoji；utf8mb4 才是完整的 UTF-8。",
            },
            {
                "question": "建表时 `CHAR(10)` 与 `VARCHAR(10)` 的核心存储区别是？",
                "options": [
                    "A. CHAR 只能存数字，VARCHAR 只能存英文",
                    "B. VARCHAR 长度固定不可变",
                    "C. CHAR 定长存储适合固定长度编码，VARCHAR 变长存储按实际字符长度+长度前缀占空间",
                    "D. 两者在磁盘存储上完全没有任何区别",
                ],
                "answer": "C. CHAR 定长存储适合固定长度编码，VARCHAR 变长存储按实际字符长度+长度前缀占空间",
                "explanation": "对于手机号、MD5 等定长字符串用 CHAR 更高效，对于标题、简介等变长文本应使用 VARCHAR。",
            },
            {
                "question": "在 MySQL 8.0 中，需要支持事务、行级锁与外键约束时，建表应选用的存储引擎是？",
                "options": [
                    "A. MyISAM",
                    "B. MEMORY",
                    "C. CSV",
                    "D. InnoDB",
                ],
                "answer": "D. InnoDB",
                "explanation": "InnoDB 是 MySQL 默认存储引擎，完整支持 ACID 事务、行级锁、MVCC 和外键。",
            },
        ],
        "基础查询": [
            {
                "question": "在 SQL 中，判断某字段 `next_review_date` 是否为空值（NULL），正确写法是？",
                "options": [
                    "A. WHERE next_review_date IS NULL",
                    "B. WHERE next_review_date = NULL",
                    "C. WHERE next_review_date == 'NULL'",
                    "D. WHERE next_review_date != ''",
                ],
                "answer": "A. WHERE next_review_date IS NULL",
                "explanation": "SQL 采用三值逻辑，任何值与 NULL 做 `=` 比较结果均为 UNKNOWN，必须用 `IS NULL` / `IS NOT NULL`。",
            },
            {
                "question": "以下 SQL 语句的标准逻辑执行顺序是？",
                "options": [
                    "A. SELECT → FROM → WHERE → ORDER BY → LIMIT",
                    "B. FROM → WHERE → SELECT → ORDER BY → LIMIT",
                    "C. WHERE → FROM → ORDER BY → SELECT → LIMIT",
                    "D. LIMIT → SELECT → FROM → WHERE → ORDER BY",
                ],
                "answer": "B. FROM → WHERE → SELECT → ORDER BY → LIMIT",
                "explanation": "数据库先确定数据源（FROM）并过滤行（WHERE），再投影列（SELECT），最后排序（ORDER BY）和截断（LIMIT）。",
            },
            {
                "question": "在 `SELECT ... FROM t LIMIT 10 OFFSET 20;` 中，返回的记录区间是？",
                "options": [
                    "A. 第 1 到第 10 条",
                    "B. 第 11 到第 20 条",
                    "C. 跳过前 20 条，返回第 21 到第 30 条",
                    "D. 跳过前 10 条，返回 20 条",
                ],
                "answer": "C. 跳过前 20 条，返回第 21 到第 30 条",
                "explanation": "OFFSET 指定跳过行数，LIMIT 指定最多返回行数。",
            },
        ],
        "多表关联": [
            {
                "question": "`LEFT JOIN`（左外连接）与 `INNER JOIN`（内连接）的本质区别在于？",
                "options": [
                    "A. LEFT JOIN 会保留右表全部未匹配行",
                    "B. INNER JOIN 会返回两表的笛卡尔积",
                    "C. LEFT JOIN 不需要 ON 连接条件",
                    "D. LEFT JOIN 会保留左表所有记录，右表无匹配项时对应列以 NULL 填充",
                ],
                "answer": "D. LEFT JOIN 会保留左表所有记录，右表无匹配项时对应列以 NULL 填充",
                "explanation": "INNER JOIN 仅返回两表均满足连接条件的交集行；LEFT JOIN 以左表为驱动表保留全量左表行。",
            },
            {
                "question": "在使用 `LEFT JOIN` 时，如果把右表的过滤条件误写在 `WHERE` 而非 `ON` 中（如 `WHERE b.status='done'`），可能导致什么后果？",
                "options": [
                    "A. 右表为 NULL 的未匹配行被 WHERE 过滤掉，LEFT JOIN 退化为 INNER JOIN",
                    "B. 语法直接报错无法运行",
                    "C. 左表记录被复制两倍",
                    "D. 数据库自动创建新索引",
                ],
                "answer": "A. 右表为 NULL 的未匹配行被 WHERE 过滤掉，LEFT JOIN 退化为 INNER JOIN",
                "explanation": "WHERE 在连接完成后过滤结果集，若要求右表列等于某非空值则会剔除左表未匹配行。",
            },
            {
                "question": "两张表做关联查询时，若完全漏写 `ON` 连接条件且使用 `CROSS JOIN` 或逗号连接，会产生什么结果？",
                "options": [
                    "A. 只返回第一行",
                    "B. 产生行数为 m × n 的笛卡尔积，极易拖垮数据库性能",
                    "C. 自动按主键等值关联",
                    "D. 返回空结果集",
                ],
                "answer": "B. 产生行数为 m × n 的笛卡尔积，极易拖垮数据库性能",
                "explanation": "缺少连接条件会导致左表每行与右表每行两两组合。",
            },
        ],
        "聚合与子查询": [
            {
                "question": "在包含 `GROUP BY` 的查询中，`WHERE` 与 `HAVING` 的核心分工是？",
                "options": [
                    "A. 两者完全等价，可随意互换",
                    "B. HAVING 在分组前过滤，WHERE 在分组后过滤",
                    "C. WHERE 在分组前过滤原始行且不能用聚合函数，HAVING 在分组后对聚合结果过滤",
                    "D. WHERE 只能用于数值列，HAVING 只能用于字符串列",
                ],
                "answer": "C. WHERE 在分组前过滤原始行且不能用聚合函数，HAVING 在分组后对聚合结果过滤",
                "explanation": "应尽量把行级过滤放在 WHERE 中提前减少参与分组的数据量，再用 HAVING 筛选 `COUNT(*)` / `AVG()` 条件。",
            },
            {
                "question": "关于 `COUNT(*)` 与 `COUNT(col)` 的统计差异，下列说法正确的是？",
                "options": [
                    "A. COUNT(*) 会忽略全为 NULL 的行",
                    "B. COUNT(col) 会把 NULL 值也计入总数",
                    "C. COUNT(col) 只能统计整型列",
                    "D. COUNT(*) 统计所有行数，而 COUNT(col) 会跳过 col 为 NULL 的记录",
                ],
                "answer": "D. COUNT(*) 统计所有行数，而 COUNT(col) 会跳过 col 为 NULL 的记录",
                "explanation": "聚合函数 SUM/AVG/COUNT(col) 均忽略列值为 NULL 的行，仅 COUNT(*) 按行计数。",
            },
            {
                "question": "当子查询返回集合较大且可能包含 NULL 值时，使用 `NOT EXISTS` 替代 `NOT IN` 的主要原因是？",
                "options": [
                    "A. 子查询含 NULL 时 NOT IN 会因三值逻辑返回空集，且 NOT EXISTS 可更好利用索引短路",
                    "B. MySQL 不支持 NOT IN 语法",
                    "C. NOT EXISTS 会自动去重并排序",
                    "D. NOT IN 只能用于单表查询",
                ],
                "answer": "A. 子查询含 NULL 时 NOT IN 会因三值逻辑返回空集，且 NOT EXISTS 可更好利用索引短路",
                "explanation": "`x NOT IN (1, NULL)` 等价于 `x != 1 AND x != NULL`，恒为 UNKNOWN，极易引发线上隐蔽 Bug。",
            },
        ],
        "索引与优化": [
            {
                "question": "MySQL InnoDB 存储引擎默认索引采用哪种数据结构？",
                "options": [
                    "A. 单向链表",
                    "B. B+ 树（多路平衡搜索树，叶子节点有序相连）",
                    "C. 二叉堆",
                    "D. 邻接矩阵",
                ],
                "answer": "B. B+ 树（多路平衡搜索树，叶子节点有序相连）",
                "explanation": "B+ 树扇出大、树高极低（减少磁盘 I/O），且叶子节点链表天然支持高效范围查询。",
            },
            {
                "question": "建立联合索引 `INDEX idx_abc (a, b, c)` 后，以下哪条 WHERE 条件最可能违反最左前缀原则导致索引失效？",
                "options": [
                    "A. WHERE a = 1 AND b = 2",
                    "B. WHERE a = 1 AND b = 2 AND c = 3",
                    "C. WHERE b = 2 AND c = 3（缺少最左列 a）",
                    "D. WHERE a = 1",
                ],
                "answer": "C. WHERE b = 2 AND c = 3（缺少最左列 a）",
                "explanation": "B+ 树联合索引先按 a 排序、再按 b、再按 c，跳过最左列 a 无法直接定位索引区间。",
            },
            {
                "question": "使用 `EXPLAIN` 分析慢查询时，哪项最直接说明发生了“全表扫描”亟待优化？",
                "options": [
                    "A. type = const",
                    "B. type = ref",
                    "C. type = eq_ref",
                    "D. type = ALL",
                ],
                "answer": "D. type = ALL",
                "explanation": "EXPLAIN 访问类型由优到差大致为 const > eq_ref > ref > range > index > ALL，ALL 代表全表扫描。",
            },
        ],
        "事务与隔离": [
            {
                "question": "数据库事务的 ACID 四大特性分别指？",
                "options": [
                    "A. 原子性（Atomicity）、一致性（Consistency）、隔离性（Isolation）、持久性（Durability）",
                    "B. 可用性、并发性、索引性、分布式",
                    "C. 自动性、压缩性、完整性、去重性",
                    "D. 异步性、缓存性、幂等性、延迟性",
                ],
                "answer": "A. 原子性（Atomicity）、一致性（Consistency）、隔离性（Isolation）、持久性（Durability）",
                "explanation": "InnoDB 通过 undo log 保障原子性、redo log 保障持久性、锁与 MVCC 保障隔离性，共同维持业务一致性。",
            },
            {
                "question": "MySQL InnoDB 的默认事务隔离级别是？",
                "options": [
                    "A. READ UNCOMMITTED（读未提交）",
                    "B. REPEATABLE READ（可重复读）",
                    "C. READ COMMITTED（读已提交）",
                    "D. SERIALIZABLE（串行化）",
                ],
                "answer": "B. REPEATABLE READ（可重复读）",
                "explanation": "InnoDB 默认为可重复读，借助 MVCC 快照读与间隙锁（Gap Lock）在绝大多数场景下也能防止幻读。",
            },
            {
                "question": "一个事务读到了另一个并发事务尚未提交、随后又回滚的数据，这种并发异常被称为？",
                "options": [
                    "A. 幻读（Phantom Read）",
                    "B. 不可重复读（Non-repeatable Read）",
                    "C. 脏读（Dirty Read）",
                    "D. 死锁（Deadlock）",
                ],
                "answer": "C. 脏读（Dirty Read）",
                "explanation": "读到未提交的“脏”数据称为脏读，将隔离级别提升至 READ COMMITTED 及以上即可彻底避免。",
            },
        ],
        # ================= 计算机网络 (6 个节点) =================
        "网络分层与协议栈": [
            {
                "question": "在 TCP/IP 四层（或五层）体系结构中，负责端到端进程间可靠或不可靠通信的是哪一层？",
                "options": [
                    "A. 网络接口层",
                    "B. 网络层（IP 层）",
                    "C. 传输层（TCP / UDP）",
                    "D. 物理层",
                ],
                "answer": "C. 传输层（TCP / UDP）",
                "explanation": "网络层负责主机到主机的路由转发，传输层通过端口号实现端到端进程间通信。",
            },
            {
                "question": "数据从应用层向下封装发送时，在数据链路层封装形成的协议数据单元（PDU）通常称为？",
                "options": [
                    "A. 帧（Frame）",
                    "B. 报文段（Segment）",
                    "C. 分组/数据包（Packet）",
                    "D. 比特流（Bit）",
                ],
                "answer": "A. 帧（Frame）",
                "explanation": "传输层称报文段/数据报，网络层称分组/包，数据链路层加首尾封装成帧，物理层转为比特流。",
            },
            {
                "question": "OSI 七层参考模型相比 TCP/IP 四层模型多出的独立分层主要是？",
                "options": [
                    "A. 硬件层与路由层",
                    "B. 会话层与表示层",
                    "C. 加密层与缓存层",
                    "D. 调度层与文件层",
                ],
                "answer": "B. 会话层与表示层",
                "explanation": "TCP/IP 将 OSI 的应用层、表示层和会话层统一合并为应用层。",
            },
        ],
        "数据链路与ARP": [
            {
                "question": "局域网中 ARP（地址解析协议）的核心作用是将哪两类地址进行动态映射？",
                "options": [
                    "A. 域名解析为 IP 地址",
                    "B. 端口号解析为进程 ID",
                    "C. MAC 地址解析为域名",
                    "D. 已知的 IP 地址解析为对应的 MAC 物理地址",
                ],
                "answer": "D. 已知的 IP 地址解析为对应的 MAC 物理地址",
                "explanation": "主机在以太网发送帧前，通过广播 ARP 请求查询目标 IP 对应的 MAC 地址并写入本地 ARP 缓存。",
            },
            {
                "question": "以太网二层交换机（Switch）在转发数据帧时，主要依据哪张表决定从哪个端口发出？",
                "options": [
                    "A. 通过自学习动态维护的 MAC 地址转发表",
                    "B. BGP 自治系统路由表",
                    "C. DNS 权威域名解析表",
                    "D. 操作系统的页表",
                ],
                "answer": "A. 通过自学习动态维护的 MAC 地址转发表",
                "explanation": "交换机读取帧的源 MAC 学习端口映射，查目的 MAC 实现精确单播转发，隔离冲突域。",
            },
            {
                "question": "数据链路层常用的 CRC（循环冗余校验）技术主要用于解决什么问题？",
                "options": [
                    "A. 加密传输内容防止窃听",
                    "B. 高效检测帧在信道传输过程中是否出现比特差错",
                    "C. 为局域网设备动态分配 IP 地址",
                    "D. 压缩图片和视频体积",
                ],
                "answer": "B. 高效检测帧在信道传输过程中是否出现比特差错",
                "explanation": "CRC 通过模 2 除法生成校验序列 FCS，接收方验算余数非 0 即判定发生误码并丢弃该帧。",
            },
        ],
        "IP寻址与路由转发": [
            {
                "question": "在 CIDR 无分类编址中，网段 `192.168.10.0/26` 最多可分配多少个可用主机 IP 地址？",
                "options": [
                    "A. 64 个",
                    "B. 30 个",
                    "C. 62 个",
                    "D. 126 个",
                ],
                "answer": "C. 62 个",
                "explanation": "/26 剩余 6 位主机号共 2⁶=64 个地址，扣除全 0 网络地址和全 1 广播地址后可用主机数为 62。",
            },
            {
                "question": "IPv4 首部中的 TTL（Time To Live）字段每经过一台路由器减 1，其根本目的是？",
                "options": [
                    "A. 统计数据包经过的物理公里数",
                    "B. 限制最大并发连接数",
                    "C. 提升 Wi-Fi 信号强度",
                    "D. 防止路由环路导致数据包在网络中无限循环转发",
                ],
                "answer": "D. 防止路由环路导致数据包在网络中无限循环转发",
                "explanation": "当 TTL 减至 0 时路由器丢弃该包并回送 ICMP 超时报文，这也是 traceroute 的核心原理。",
            },
            {
                "question": "路由器查路由表进行分组转发时，当目的 IP 同时匹配多条路由表项，遵循的匹配原则是？",
                "options": [
                    "A. 最长前缀匹配原则（选择子网掩码位数最多的表项）",
                    "B. 最短前缀匹配原则",
                    "C. 随机任选一条路径",
                    "D. 永远优先选择默认路由 0.0.0.0/0",
                ],
                "answer": "A. 最长前缀匹配原则（选择子网掩码位数最多的表项）",
                "explanation": "掩码越长说明该路由指向的目标网段越精确，默认路由 /0 仅在无更精确表项时兜底命中。",
            },
        ],
        "TCP可靠传输与拥塞控制": [
            {
                "question": "TCP 建立连接采用“三次握手”而非“两次握手”，最核心的工程原因是？",
                "options": [
                    "A. 两次握手无法携带端口号",
                    "B. 防止已失效的旧连接请求报文突然到达服务端，导致服务端单方面误开连接浪费资源",
                    "C. 三次握手可以完全替代 TLS 加密",
                    "D. 只有三次握手才能发送超过 1KB 的数据",
                ],
                "answer": "B. 防止已失效的旧连接请求报文突然到达服务端，导致服务端单方面误开连接浪费资源",
                "explanation": "三次握手确认了双方发送和接收能力均正常，并同步了双方初始序列号（ISN）。",
            },
            {
                "question": "TCP 主动关闭连接的一方在发送最后一个 ACK 后，为何需要等待 `2MSL`（TIME_WAIT 状态）？",
                "options": [
                    "A. 为了立即复用同一端口避免耗时",
                    "B. 为了等待 DNS 缓存彻底过期",
                    "C. 确保被动关闭方可靠收到 ACK（若丢失可重传），并让本次连接残留旧报文在网络中自然消逝",
                    "D. 为了清空操作系统整个物理内存",
                ],
                "answer": "C. 确保被动关闭方可靠收到 ACK（若丢失可重传），并让本次连接残留旧报文在网络中自然消逝",
                "explanation": "2MSL 兼顾了四次挥手末尾 ACK 重传可靠性与新旧同四元组连接报文隔离。",
            },
            {
                "question": "在 TCP 拥塞控制中，当拥塞窗口 `cwnd` 小于慢开始门限 `ssthresh` 时，每经过一个 RTT，`cwnd` 如何增长？",
                "options": [
                    "A. 每次线性加 1",
                    "B. 保持恒定不变",
                    "C. 随机增减",
                    "D. 指数级翻倍增长（慢开始阶段）",
                ],
                "answer": "D. 指数级翻倍增长（慢开始阶段）",
                "explanation": "慢开始阶段 cwnd 按指数翻倍快速探测带宽，到达 ssthresh 后转入拥塞避免阶段线性加 1 增长。",
            },
        ],
        "HTTP与HTTPS安全通信": [
            {
                "question": "关于 HTTP/1.1 的常见请求方法，以下哪组全部满足语义上的“幂等性”（多次执行结果一致）？",
                "options": [
                    "A. GET、PUT、DELETE",
                    "B. POST、PATCH、CONNECT",
                    "C. 只有 POST",
                    "D. 所有方法都不具有幂等性",
                ],
                "answer": "A. GET、PUT、DELETE",
                "explanation": "GET 查询无副作用，PUT 全量替换与 DELETE 删除重复执行最终资源状态一致；POST 创建新资源通常非幂等。",
            },
            {
                "question": "HTTPS（TLS）握手建立安全通道时，为什么同时结合了非对称加密与对称加密？",
                "options": [
                    "A. 非对称加密无法加密短数据",
                    "B. 利用非对称加密安全协商会话密钥与验证证书，再用高效的对称加密保护后续大量业务数据",
                    "C. 对称加密不能在浏览器中运行",
                    "D. 仅仅为了增加网络延迟",
                ],
                "answer": "B. 利用非对称加密安全协商会话密钥与验证证书，再用高效的对称加密保护后续大量业务数据",
                "explanation": "混合加密体系兼具公钥基础设施的密钥分发安全性与 AES/ChaCha20 对称加密的高吞吐低开销。",
            },
            {
                "question": "HTTP 状态码 `304 Not Modified` 通常出现在哪种场景？",
                "options": [
                    "A. 服务器内部抛出未捕获异常",
                    "B. 客户端请求的资源已被永久删除",
                    "C. 客户端带条件请求（如 If-None-Match/ETag）经服务端校验资源未变，直接复用本地协商缓存",
                    "D. 请求因缺少身份令牌被拒绝访问",
                ],
                "answer": "C. 客户端带条件请求（如 If-None-Match/ETag）经服务端校验资源未变，直接复用本地协商缓存",
                "explanation": "304 响应不带消息体，大幅节省带宽并加速 Web 页面加载。",
            },
        ],
        "DNS与Socket编程实战": [
            {
                "question": "在 Python `socket` 编写并发 TCP 服务器时，服务端监听并接受客户端连接的标准调用顺序是？",
                "options": [
                    "A. connect → listen → bind → accept",
                    "B. accept → socket → listen → bind",
                    "C. send → bind → accept → listen",
                    "D. socket → bind → listen → accept",
                ],
                "answer": "D. socket → bind → listen → accept",
                "explanation": "服务端先创建套接字，绑定 IP 与端口，进入被动监听队列，再通过 accept 取出已完成三次握手的连接。",
            },
            {
                "question": "DNS 域名解析默认使用哪个传输层协议和端口号进行常规短报文查询？",
                "options": [
                    "A. UDP 53 端口（响应超长或区域传送时自动回退至 TCP 53）",
                    "B. TCP 80 端口",
                    "C. UDP 443 端口",
                    "D. TCP 22 端口",
                ],
                "answer": "A. UDP 53 端口（响应超长或区域传送时自动回退至 TCP 53）",
                "explanation": "DNS 查询报文短小且追求低延迟，默认使用无连接的 UDP 53 端口以省去握手开销。",
            },
            {
                "question": "基于 TCP 字节流协议进行 Socket 编程时，出现所谓“粘包/半包”现象的根本原因是？",
                "options": [
                    "A. 网卡硬件发生故障",
                    "B. TCP 是面向字节流而非消息边界的协议，需在应用层通过定长、分隔符或长度前缀显式拆包",
                    "C. Python 字符串不支持 UTF-8 编码",
                    "D. TCP 不会保证数据包按序到达",
                ],
                "answer": "B. TCP 是面向字节流而非消息边界的协议，需在应用层通过定长、分隔符或长度前缀显式拆包",
                "explanation": "TCP 底层可合并或拆分发送缓冲区字节，应用层必须定义消息帧边界（如 HTTP Content-Length 或包头长度字段）。",
            },
        ],
        # ================= 操作系统 (6 个节点) =================
        "进程与线程模型": [
            {
                "question": "在现代操作系统中，进程与线程最核心的资源与调度分工是？",
                "options": [
                    "A. 线程是资源分配的基本单位，进程是 CPU 调度的基本单位",
                    "B. 进程和线程完全相同，只是命名习惯不同",
                    "C. 进程是资源分配的基本单位，线程是 CPU 独立调度的基本单位且共享进程地址空间",
                    "D. 同一个进程内的多个线程无法共享堆内存",
                ],
                "answer": "C. 进程是资源分配的基本单位，线程是 CPU 独立调度的基本单位且共享进程地址空间",
                "explanation": "同一进程的线程共享代码段、堆和打开文件表，仅私有栈和寄存器上下文，切换开销远小于进程。",
            },
            {
                "question": "当一个正在运行的进程因等待磁盘 I/O 完成而主动让出 CPU 时，其状态转换路径是？",
                "options": [
                    "A. 运行态 → 阻塞（等待）态；I/O 完成后进入就绪态等待调度",
                    "B. 运行态 → 直接销毁",
                    "C. 阻塞态 → 直接跳过就绪态变为运行态",
                    "D. 就绪态 → 直接变为阻塞态",
                ],
                "answer": "A. 运行态 → 阻塞（等待）态；I/O 完成后进入就绪态等待调度",
                "explanation": "I/O 就绪中断只会把进程唤醒至就绪队列，能否立刻上 CPU 仍取决于调度器决策。",
            },
            {
                "question": "由于 CPython 存在 GIL（全局解释器锁），在 Python 中应对 CPU 密集型计算任务通常应优先选用？",
                "options": [
                    "A. 单线程死循环",
                    "B. 多进程（multiprocessing）或释放 GIL 的 C/NumPy 扩展",
                    "C. 仅增大列表长度",
                    "D. 纯粹增加 Python 多线程数量",
                ],
                "answer": "B. 多进程（multiprocessing）或释放 GIL 的 C/NumPy 扩展",
                "explanation": "GIL 限制同一进程内同一时刻仅一个线程执行 Python 字节码；多进程各自拥有独立解释器可跑满多核。",
            },
        ],
        "CPU调度算法": [
            {
                "question": "在所有非抢占式批处理调度算法中，能使平均等待时间达到理论最优的算法是？",
                "options": [
                    "A. 先来先服务（FCFS）",
                    "B. 随机调度",
                    "C. 最高响应比优先的逆序",
                    "D. 最短作业优先（SJF）",
                ],
                "answer": "D. 最短作业优先（SJF）",
                "explanation": "SJF 优先执行耗时最短的任务可最小化平均等待时间，但可能引发长作业“饥饿”现象。",
            },
            {
                "question": "分时操作系统广泛采用时间片轮转（RR）调度，若时间片设置过小会导致什么问题？",
                "options": [
                    "A. 进程上下文切换过于频繁，系统开销占比大幅升高，有效吞吐率下降",
                    "B. 退化为先来先服务（FCFS），交互响应变慢",
                    "C. 彻底消除所有进程同步问题",
                    "D. CPU 无法响应任何硬件中断",
                ],
                "answer": "A. 进程上下文切换过于频繁，系统开销占比大幅升高，有效吞吐率下降",
                "explanation": "时间片过大则交互响应差（趋近 FCFS），过小则上下文切换开销占主导，需折中调优。",
            },
            {
                "question": "多级反馈队列（MLFQ）调度算法能够兼顾短交互任务响应速度与长计算任务公平性的关键机制是？",
                "options": [
                    "A. 所有任务永远固定在同一个优先级队列中",
                    "B. 高优先级队列时间片短、用完时间片后降级到下一级队列，并配合老化/周期提升防饥饿",
                    "C. 拒绝接收任何长时间运行的进程",
                    "D. 要求用户提前精确填写每个进程的 CPU 耗时",
                ],
                "answer": "B. 高优先级队列时间片短、用完时间片后降级到下一级队列，并配合老化/周期提升防饥饿",
                "explanation": "MLFQ 通过历史运行行为动态识别 I/O 交互型与 CPU 密集型进程，是现代通用 OS 调度器的经典蓝本。",
            },
        ],
        "并发同步与死锁": [
            {
                "question": "产生死锁（Deadlock）必须同时满足的四个必要条件是互斥、占有并等待、不可剥夺以及？",
                "options": [
                    "A. 内存溢出",
                    "B. 磁盘空间不足",
                    "C. 循环等待（Circular Wait）",
                    "D. CPU 主频过低",
                ],
                "answer": "C. 循环等待（Circular Wait）",
                "explanation": "破坏四个必要条件之一即可预防死锁，工程中最常用的是按全局统一编号顺序加锁以打破循环等待。",
            },
            {
                "question": "在经典信号量（Semaphore）机制中，当信号量初值为 1 且按 `P(mutex) ... 临界区 ... V(mutex)` 配对使用时，其作用是？",
                "options": [
                    "A. 实现允许无限个线程同时进入临界区",
                    "B. 替代操作系统的虚拟内存分页",
                    "C. 自动检测程序中的语法错误",
                    "D. 实现临界区的互斥访问，防止竞态条件破坏共享数据",
                ],
                "answer": "D. 实现临界区的互斥访问，防止竞态条件破坏共享数据",
                "explanation": "二元信号量（互斥锁）确保同一时刻最多只有一个执行流进入临界区修改共享状态。",
            },
            {
                "question": "银行家算法（Banker's Algorithm）属于操作系统处理死锁的哪类策略？",
                "options": [
                    "A. 死锁避免（动态检查资源分配后系统是否仍处于安全状态）",
                    "B. 死锁发生后的强制重启",
                    "C. 忽略死锁（鸵鸟算法）",
                    "D. 静态编译期语法检查",
                ],
                "answer": "A. 死锁避免（动态检查资源分配后系统是否仍处于安全状态）",
                "explanation": "银行家算法在每次试探性分配资源前寻找安全序列，仅当存在安全序列时才批准本次分配。",
            },
        ],
        "虚拟内存与页面置换": [
            {
                "question": "分页存储管理中，引入快表（TLB，转换后备缓冲器）的主要目的是？",
                "options": [
                    "A. 扩大磁盘硬盘容量",
                    "B. 利用高速相联存储器缓存近期热点的页表项，大幅加速虚拟地址到物理地址的转换",
                    "C. 替代 CPU 算术逻辑单元（ALU）",
                    "D. 永久保存用户文档",
                ],
                "answer": "B. 利用高速相联存储器缓存近期热点的页表项，大幅加速虚拟地址到物理地址的转换",
                "explanation": "若无 TLB，每次访存都需先查内存多级页表；TLB 命中率极高（常超 98%），可省去绝大部分页表访存。",
            },
            {
                "question": "下列哪种页面置换算法可能出现反直觉的“Belady 异常”（分配物理页框增多反而缺页率上升）？",
                "options": [
                    "A. 最近最久未使用（LRU）",
                    "B. 最佳置换算法（OPT）",
                    "C. 先进先出置换算法（FIFO）",
                    "D. 所有栈式置换算法",
                ],
                "answer": "C. 先进先出置换算法（FIFO）",
                "explanation": "LRU 和 OPT 满足栈包含性质绝无 Belady 异常；FIFO 仅按装入时间淘汰，可能把频繁访问的老页换出。",
            },
            {
                "question": "当系统并发进程过多、每个进程分得的物理页框远小于其工作集大小时，系统大部分时间都在频繁换入换出页面，这种现象称为？",
                "options": [
                    "A. 管道阻塞",
                    "B. 优先级反转",
                    "C. 缓存穿透",
                    "D. 抖动 / 颠簸（Thrashing）",
                ],
                "answer": "D. 抖动 / 颠簸（Thrashing）",
                "explanation": "发生抖动时 CPU 利用率断崖式暴跌，需通过工作集模型控制多道程序度或增加物理内存来缓解。",
            },
        ],
        "文件系统与磁盘IO": [
            {
                "question": "在 Linux ext4 等类 Unix 文件系统中，文件权限、大小、时间戳及数据块指针等元数据主要存放在哪里？",
                "options": [
                    "A. 索引节点（inode）中，目录项仅保存文件名到 inode 号的映射",
                    "B. 直接写在文件名字符串里",
                    "C. 只保存在浏览器 Cookie 中",
                    "D. 全部写死在 CPU 缓存里",
                ],
                "answer": "A. 索引节点（inode）中，目录项仅保存文件名到 inode 号的映射",
                "explanation": "文件名与元数据解耦的设计使硬链接（多目录项指向同一 inode）成为可能。",
            },
            {
                "question": "在 Linux 中，硬链接（Hard Link）与软链接（符号链接 Symbolic Link）的关键区别是？",
                "options": [
                    "A. 硬链接可以跨不同文件系统创建，软链接不能",
                    "B. 硬链接共享同一 inode 号且删原文件名后数据仍在；软链接是独立 inode 保存目标路径，原文件删除即失效",
                    "C. 软链接不能指向目录",
                    "D. 两者底层实现完全一致",
                ],
                "answer": "B. 硬链接共享同一 inode 号且删原文件名后数据仍在；软链接是独立 inode 保存目标路径，原文件删除即失效",
                "explanation": "只有当某 inode 的硬链接计数与打开文件句柄数均归零时，文件系统才会真正回收磁盘块。",
            },
            {
                "question": "传统机械硬盘的电梯算法（SCAN）相比先来先服务（FCFS）磁盘调度的核心优势是？",
                "options": [
                    "A. 让磁头随机跳动以测试机械强度",
                    "B. 无需旋转盘片即可读取数据",
                    "C. 磁头沿单一方向顺次服务沿途磁道请求再折返，显著减少平均寻道距离并避免饥饿",
                    "D. 将机械硬盘容量翻倍",
                ],
                "answer": "C. 磁头沿单一方向顺次服务沿途磁道请求再折返，显著减少平均寻道距离并避免饥饿",
                "explanation": "SCAN 像电梯一样单向扫描再反向，避免 SSTF 导致边缘磁道请求长期饥饿的问题。",
            },
        ],
        "Linux系统调用与实战": [
            {
                "question": "应用程序调用 `read()` / `write()` 等系统调用时，CPU 需要从用户态切换到内核态，核心目的是？",
                "options": [
                    "A. 提高单条加法指令的频率",
                    "B. 让普通程序可以随意修改其他进程内存",
                    "C. 关闭虚拟内存保护",
                    "D. 通过特权级隔离保护硬件与内核关键数据结构，由内核安全代为执行受控特权操作",
                ],
                "answer": "D. 通过特权级隔离保护硬件与内核关键数据结构，由内核安全代为执行受控特权操作",
                "explanation": "用户态（Ring 3）无法直接操作外设与页表，必须通过陷入指令（syscall/int）经统一门控进入内核态（Ring 0）。",
            },
            {
                "question": "在 Linux 中使用 `fork()` 创建子进程时，现代内核采用的“写时复制（Copy-On-Write, COW）”机制意味着？",
                "options": [
                    "A. 创建瞬间父子进程共享只读物理页，仅当任一方尝试写入某页时才复制该物理页",
                    "B. fork() 会把整个物理内存逐字节拷贝两份才返回",
                    "C. 父子进程永远不能修改任何变量",
                    "D. 子进程无法执行 exec() 加载新程序",
                ],
                "answer": "A. 创建瞬间父子进程共享只读物理页，仅当任一方尝试写入某页时才复制该物理页",
                "explanation": "COW 让 `fork() + exec()` 组合极其高效，避免了随后即被覆盖的内存无谓复制。",
            },
            {
                "question": "在 Linux 高并发网络编程中，`epoll` 相比传统 `select` 性能大幅领先的关键原因是？",
                "options": [
                    "A. epoll 限制最多同时监听 1024 个文件描述符",
                    "B. epoll 基于内核红黑树管理句柄与回调就绪链表，无需每次线性扫描全部 fd 且无 1024 上限",
                    "C. epoll 每次调用都必须把全量 fd 数组从用户态重新拷贝到内核态",
                    "D. epoll 只能在单核 CPU 上运行",
                ],
                "answer": "B. epoll 基于内核红黑树管理句柄与回调就绪链表，无需每次线性扫描全部 fd 且无 1024 上限",
                "explanation": "在连接数上万但活跃连接较少的 C10K 场景下，epoll 的时间复杂度由 O(N) 降至 O(活跃连接数)。",
            },
        ],
    }


def get_mock_sample_questions_zyh(node_name: str, subject: str = "") -> list[dict[str, Any]]:
    """根据知识点名返回真实工科专业单选题；未知自定义节点则返回通用计算机工程基础题。"""
    bank = get_node_question_bank_zyh()
    matched = bank.get(node_name)
    if matched is None:
        # 模糊匹配后缀（例如自定义路线带学科前缀 "操作系统·核心概念"）
        for key, qs in bank.items():
            if key in node_name or node_name in key:
                matched = qs
                break

    if matched is None:
        subj_label = subject or "计算机工程"
        matched = [
            {
                "question": f"在学习【{subj_label} - {node_name}】时，设计自动化单元测试最核心的验收原则是？",
                "options": [
                    "A. 只测试最简单的正常输入，忽略边界值",
                    "B. 让测试用例互相依赖全局状态以节省代码",
                    "C. 同时覆盖正常路径、空值/越界等边界输入与异常回滚，且用例可独立重复运行",
                    "D. 只要程序能启动就无需断言返回值",
                ],
                "answer": "C. 同时覆盖正常路径、空值/越界等边界输入与异常回滚，且用例可独立重复运行",
                "explanation": "高质量单元测试应具备独立性、可重复性与边界覆盖能力，确保重构不引入回归缺陷。",
            },
            {
                "question": f"在实现【{node_name}】相关模块并做性能调优时，最科学的工程排查流程是？",
                "options": [
                    "A. 凭直觉先重写全部底层代码",
                    "B. 先通过基准测试与剖析（Profiling）定位真实热点瓶颈，再针对性优化并对比前后耗时",
                    "C. 把所有函数合并成一个超长函数以减少调用开销",
                    "D. 关闭全部异常捕获逻辑",
                ],
                "answer": "B. 先通过基准测试与剖析（Profiling）定位真实热点瓶颈，再针对性优化并对比前后耗时",
                "explanation": "过早优化是万恶之源，应以实测数据定位关键路径瓶颈后再进行算法或数据结构级优化。",
            },
            {
                "question": f"在团队协作开发【{node_name}】模块时，防止多分支合并冲突与配置泄漏的最佳实践是？",
                "options": [
                    "A. 所有成员直接向 main 分支强推代码",
                    "B. 把本机密钥与数据库二进制文件全部提交进 Git 仓库",
                    "C. 从不拉取远端更新，最后一天统一覆盖",
                    "D. 按模块划清接口契约与开发分支，敏感配置放入 .env 并通过 .gitignore 隔离",
                ],
                "answer": "D. 按模块划清接口契约与开发分支，敏感配置放入 .env 并通过 .gitignore 隔离",
                "explanation": "清晰接口契约、分支隔离与环境变量配置管理是现代软件工程的基础规范。",
            },
        ]

    return [dict(item, id=idx) for idx, item in enumerate(matched, start=1)]
