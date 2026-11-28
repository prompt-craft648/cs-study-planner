# 工科多源学习资源与动态规划助手（CS Study Planner）

> 广州商学院 · 现代信息产业学院 2026—2027 学年第 1 学期《Python程序设计》课程设计项目  
> 班级：软工（创新班）2404 ｜ 指导教师：董佳琦

## 1. 小组成员与分工

| 成员 | 角色 | 学号 | 函数后缀红线 | 负责模块与目录 |
| :--- | :--- | :--- | :---: | :--- |
| 赵殷昊 | 组长 | `202412390430` | `_zyh` | `app.py`、`services/`、`ui/`（AI 助学、界面交互、Plotly 看板、导出与测试部署） |
| 李政 | 组员 | 待补 | `_lz` | `core/`、`data/`、`tests/test_core_lz.py`（SQLite 数据库、多源采集与缓存、SM-2 遗忘曲线、动态规划算法） |

## 2. 项目目录结构

```text
cs-study-planner/
├── app.py                   # Streamlit 主界面入口（赵殷昊）
├── core/                    # 后端数据库、采集推荐、SM-2 与动态规划核心模块（李政）
├── data/                    # SQLite 本地库（运行时生成）与离线种子资源（李政）
├── services/                # AI 导读/出题与复习报告导出服务（赵殷昊）
├── ui/                      # Streamlit 多页面视图与 Plotly 可视化看板（赵殷昊）
├── tests/                   # 单元测试与接口自测脚本
├── docs/                    # AI 辅助编程交互记录、会议纪要等协作文档
├── .env.example             # 环境变量模板（复制为 .env 使用）
├── .gitignore               # Git 忽略规则
└── requirements.txt         # 项目 Python 依赖清单
```

## 3. 编码与协作红线

1. **函数命名红线（扣分重灾区）**：所有自定义函数与类内自定义方法必须以本人姓名首字母缩写结尾（赵殷昊为 `_zyh`，李政为 `_lz`），仅保留 `__init__` 等 Python 内置魔术方法不加后缀。
2. **目录物理隔离**：`core/` 与 `data/` 由李政维护，`app.py`、`services/`、`ui/` 由赵殷昊维护；`core/` 内严禁引入 `streamlit` 或使用 `input()`。
3. **Git 分支协作规范**：
   - `main`：稳定主干分支，仅合入通过阶段验收的代码；
   - `dev-zyh`：赵殷昊日常开发分支；
   - `dev-lz`：李政日常开发分支（首次拉取后自行创建并推送）。
   - 每次完成小功能及时 `commit` 并 `push`，阶段复核通过后再合并到 `main`。

## 4. 环境安装与运行（后续完善）

```powershell
# 1. 创建并激活虚拟环境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动界面（阶段二起生效）
streamlit run app.py
```
