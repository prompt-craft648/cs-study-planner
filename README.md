# 工科多源学习资源与动态规划助手（CS-Planner）

[![CI](https://github.com/prompt-craft648/cs-study-planner/actions/workflows/ci.yml/badge.svg)](https://github.com/prompt-craft648/cs-study-planner/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-2563EB)
![Streamlit](https://img.shields.io/badge/Streamlit-%3E%3D1.67.0-059669)
![License: MIT](https://img.shields.io/badge/License-MIT-6D28D9)

> 广州商学院 · 现代信息产业学院 2026—2027 学年第 1 学期《Python程序设计》课程设计项目  
> 班级：软工（创新班）2404 ｜ 指导教师：董佳琦

## 1. 项目简介

面向计算机及工科大学生自主学习场景，打通 **“GitHub + Gitee 并发多源聚合与语义推荐 → 热门专业课程 DAG 模板、关键路径分析与考试倒排 → 5 学科 33 节点 99 题专业题库 / Anki 主动回忆闪卡 / 错题回炉与可作答举一反三 / 流式学情感知 AI 学习教练 → 改进 SM-2 遗忘曲线、未来 7 天复习积压预测与全科负荷看板 → 番茄钟与单事务批量打卡 → 单科/全科 Word、Markdown、CSV、错题本、`.ics` 日历导出与 JSON 全量备份”** 完整闭环，内置 4 套高对比护眼浅色主题（URL 状态同步）、断网 SQLite 缓存（覆盖 8 门核心学科 42 条精选种子资源）、5 大主流大模型一键预设、密钥脱敏零回显与一键重置演示库机制。

## 2. 系统界面预览

> 采用现代学术工科学习工作台浅色护眼主题（`#F8FAFC` 画布 + `#FFFFFF` 纯白卡片 + `#2563EB` 工程钴蓝）与纯本地字体栈（断网秒开、适合长时间刷题与明亮教室投影）。

### 学情总览看板（KPI、今日优先行动、SM-2 遗忘曲线与状态分布）
![学情总览看板](docs/images/dashboard_overview.png)

### 交互式知识前置依赖拓扑图（DAG 实时学情）与 9 列 SM-2 参数明细表
![知识前置依赖拓扑图与明细表](docs/images/dashboard_dag_graph.png)

### 动态学习规划器（考试倒排测算、精准进度条与可折叠时间线）
![动态学习规划器](docs/images/dynamic_planner.png)

### AI 刷题与错题本（21 节点专业题库、随机洗牌与一键重练）
![AI 刷题与错题本](docs/images/ai_quiz_view.png)

## 3. 小组成员与分工

| 成员 | 角色 | 学号 | 函数后缀红线 | 负责模块与目录 |
| :--- | :--- | :--- | :---: | :--- |
| 赵殷昊 | 组长 | `202412390430` | `_zyh` | `app.py`、`services/`、`ui/`、`scripts/`、`.github/`（流式 AI 学习教练、Anki 闪卡速记、33 节点 99 题专业题库、全科对比与每日负荷双图、4 套护眼主题、自定义节点 CRUD、番茄钟与批量打卡、单科/全科 Word/MD/CSV/`.ics` 导出、JSON 备份恢复与全链路压测） |
| 李政 | 组员 | `202412390415` | `_lz` | `core/`、`data/`、`tests/test_core_lz.py`（SQLite 二级索引/事务/全局快照统计/备份恢复、GitHub+Gitee 并发采集与语义推荐、改进 SM-2 与 7 天复习预测、DAG 关键路径与考试感知动态排程、8 科 42 条种子资源） |

### 分支隔离与双端同步规范

- **代码红线隔离**：`core/`、`data/seed_resources.json` 与 `tests/test_core_lz.py` 归属 `dev-lz`（函数全带 `_lz`）；`app.py`、`services/`、`ui/`、`scripts/`、`.github/` 归属 `dev-zyh`（函数全带 `_zyh`），双方互不直接修改对方模块。
- **双平台同步**：本地 `origin`（Gitee 团队协同主仓）与 `github`（GitHub 作品集与 CI 仓库）保持 `main`、`dev-zyh`、`dev-lz` 三分支同步。

## 4. 项目目录结构

```text
cs-study-planner/
├── app.py                        # Streamlit 主界面入口（赵殷昊）
├── 启动系统.bat                  # Windows 一键安装与启动脚本（赵殷昊）
├── .github/workflows/ci.yml      # GitHub Actions 双端自动测试与 AST 红线巡检
├── .streamlit/config.toml        # 现代学术浅色护眼主题（纯本地字体，断网秒开）
├── core/                         # 后端核心引擎（李政，函数全带 _lz）
│   ├── models.py                 # 4 个 dataclass 数据模型
│   ├── database.py               # SQLite 四表、4 条二级索引、全局快照统计、事务 CRUD 与备份恢复
│   ├── fetcher.py                # GitHub + Gitee 并发检索、垃圾过滤、难度/标签推断与节点语义推荐
│   ├── forgetting.py             # 改进 SM-2 测验反馈、14天遗忘曲线、到期筛选与 7 天复习积压预测
│   └── planner.py                # Kahn 拓扑排序、DAG 关键路径、单事务批量打卡与动态重排（含考试预警）
├── data/                         # 本地 SQLite 数据库（自动生成）与 8 科 42 条精选种子 JSON
├── services/                     # 数据桥接、AI 助学与报告导出（赵殷昊，函数全带 _zyh）
│   ├── data_bridge.py            # 零裸 SQL 薄封装桥接层（LRU 读缓存、全科统计、关键路径、7 天预测、节点 CRUD 与备份恢复）
│   ├── ai_helper.py              # GitHub/Gitee README 导读、5 套 CS 专业路线模板、流式 AI 教练、大模型预设、洗牌出题与错题剖析
│   ├── exporter.py               # 单科/全科 Markdown & Word (.docx)、UTF-8-BOM CSV、错题精编本与 RFC 5545 日历 (.ics) 导出
│   └── mock_provider.py          # 5 学科 33 节点 99 道真实工科专业题库与离线兜底数据
├── ui/                           # 5 大 Streamlit 交互页面与 7 张 Apache ECharts 可视化（赵殷昊）
├── tests/test_core_lz.py         # M1~M5 后端核心自测套件（李政）
├── scripts/test_e2e_zyh.py       # 阶段五全链路压测与全项目 AST 红线巡检（赵殷昊）
├── docs/                         # 部署说明、AI 辅助编程交互记录、小组会议纪要
├── .env.example                  # 可选 API 配置模板（复制为 .env 使用，不入库）
└── requirements.txt              # 项目依赖清单（锁定 streamlit>=1.67.0）
```

## 5. 快速启动与测试验证

- **一键启动（Windows）**：直接双击根目录 **`启动系统.bat`**（自动建虚拟环境、装依赖、初始化库并打开浏览器）。
- **答辩前一键复位数据**：进入左侧 **「报告导出与设置」** → 勾选确认后点击 **「一键重置演示数据库」**，即可将全部演示日期重新对齐至当日。
- **详细部署与排错**：见 [docs/安装与部署运行说明.md](docs/安装与部署运行说明.md)。
- **运行全部自动化测试**：
  ```powershell
  .\.venv\Scripts\python.exe -X utf8 tests/test_core_lz.py
  .\.venv\Scripts\python.exe -X utf8 scripts/test_e2e_zyh.py
  ```
