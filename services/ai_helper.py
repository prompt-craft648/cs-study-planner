# -*- coding: utf-8 -*-
"""
AI 助学服务层（赵殷昊维护）。
提供基于项目绝对路径的环境变量读取、密钥脱敏、GitHub README 中文导读、
任意计算机学科路线生成、知识点 AI 出题（含选项随机洗牌）与 API 连通测试；
在未配置 API Key 或网络异常时，全部能力均自动降级为真实工科专业离线题库与结构化兜底方案。
所有自定义函数严格以 _zyh 结尾。
"""

from collections.abc import Iterator
import hashlib
import json
import logging
import os
import random
import re
from typing import Any
from urllib.parse import urlparse

import requests

from services.mock_provider import get_mock_sample_questions_zyh

LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ENV_PATH = os.path.join(PROJECT_ROOT, ".env")
_ENV_CACHE: dict[tuple[str, int], dict[str, str]] = {}


def mask_secret_zyh(secret: str) -> str:
    """对敏感 API Key 做前端脱敏展示，仅保留末尾 4 位，防止明文密钥回传浏览器。"""
    cleaned = secret.strip() if isinstance(secret, str) else ""
    if not cleaned:
        return "未配置"
    if len(cleaned) <= 4:
        return "****"
    return f"****{cleaned[-4:]}"


def load_env_config_zyh(env_path: str = DEFAULT_ENV_PATH) -> dict[str, str]:
    """安全读取环境变量及项目根目录 .env 文件中的 AI 与 GitHub 配置（带 mtime 缓存）。"""
    keys = ("AI_API_KEY", "AI_BASE_URL", "AI_MODEL", "GITHUB_TOKEN")
    config = {
        "AI_API_KEY": os.environ.get("AI_API_KEY", "").strip(),
        "AI_BASE_URL": os.environ.get("AI_BASE_URL", "").strip() or "https://open.bigmodel.cn/api/paas/v4/",
        "AI_MODEL": os.environ.get("AI_MODEL", "").strip() or "glm-4-flash",
        "GITHUB_TOKEN": os.environ.get("GITHUB_TOKEN", "").strip(),
    }

    try:
        if env_path and os.path.isfile(env_path):
            mtime_ns = os.stat(env_path).st_mtime_ns
            cache_key = (os.path.abspath(env_path), mtime_ns)
            parsed_file = _ENV_CACHE.get(cache_key)
            if parsed_file is None:
                parsed_file = {}
                with open(env_path, "r", encoding="utf-8-sig") as stream:
                    for raw_line in stream:
                        line = raw_line.strip()
                        if not line or line.startswith("#") or "=" not in line:
                            continue
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip('"').strip("'")
                        if k in keys and v:
                            parsed_file[k] = v
                _ENV_CACHE.clear()
                _ENV_CACHE[cache_key] = parsed_file
            for k, v in parsed_file.items():
                if not os.environ.get(k):
                    config[k] = v
    except OSError as exc:
        LOGGER.warning("读取 .env 配置文件失败: %s", exc)
    return config


def save_env_config_zyh(
    api_key: str = "",
    base_url: str = "",
    model: str = "",
    env_path: str = DEFAULT_ENV_PATH,
) -> bool:
    """将 AI 模型配置持久化写入本地 .env 文件（仅更新非空字段，保留注释与其他 Token）。"""
    updates: dict[str, str] = {}
    for env_key, raw_val in (
        ("AI_API_KEY", api_key),
        ("AI_BASE_URL", base_url),
        ("AI_MODEL", model),
    ):
        if isinstance(raw_val, str):
            cleaned = raw_val.replace("\r", "").replace("\n", "").strip()
            if cleaned:
                updates[env_key] = cleaned
    if not updates or not env_path:
        return False

    try:
        existing_lines: list[str] = []
        if os.path.isfile(env_path):
            with open(env_path, "r", encoding="utf-8-sig") as stream:
                existing_lines = stream.read().splitlines()

        written_keys: set[str] = set()
        new_lines: list[str] = []
        for line in existing_lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                k = stripped.split("=", 1)[0].strip()
                if k in updates:
                    if k not in written_keys:
                        new_lines.append(f"{k}={updates[k]}")
                        written_keys.add(k)
                    continue
            new_lines.append(line)

        for k, v in updates.items():
            if k not in written_keys:
                new_lines.append(f"{k}={v}")

        parent_dir = os.path.dirname(os.path.abspath(env_path))
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        tmp_path = f"{env_path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as stream:
            stream.write("\n".join(new_lines) + "\n")
        os.replace(tmp_path, env_path)

        _ENV_CACHE.clear()
        if os.path.abspath(env_path) == os.path.abspath(DEFAULT_ENV_PATH):
            for k, v in updates.items():
                if k in os.environ:
                    os.environ[k] = v
        return True
    except OSError as exc:
        LOGGER.warning("写入 .env 配置文件失败: %s", exc)
        return False


def extract_json_block_zyh(raw_text: str) -> Any:
    """从大模型返回文本中安全提取 JSON 对象或数组。"""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("空响应文本，无法解析 JSON")

    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, flags=re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    for left_ch, right_ch in (("{", "}"), ("[", "]")):
        start = cleaned.find(left_ch)
        end = cleaned.rfind(right_ch)
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])

    raise ValueError("未找到合法 JSON 结构")


def shuffle_quiz_options_zyh(question: dict[str, Any], seed_key: str = "") -> dict[str, Any]:
    """打乱单选题的选项内容并重新按 A./B./C./D. 编号，确保正确答案位置分布均匀。"""
    opts = list(question.get("options") or [])
    ans = str(question.get("answer") or "")
    if len(opts) < 2 or ans not in opts:
        return dict(question)

    strip_re = re.compile(r"^[A-Da-d][\.、\)\s]+")
    bodies = [strip_re.sub("", str(o)).strip() for o in opts]
    ans_idx = opts.index(ans)
    pairs = [(body, idx == ans_idx) for idx, body in enumerate(bodies)]

    rng = random.Random()
    if seed_key:
        digest = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:12], 16)
        rng.seed(digest)
    rng.shuffle(pairs)

    letters = ["A", "B", "C", "D", "E", "F"]
    new_opts: list[str] = []
    new_ans = ""
    for i, (body, is_correct) in enumerate(pairs):
        prefix = letters[i] if i < len(letters) else str(i + 1)
        formatted = f"{prefix}. {body}"
        new_opts.append(formatted)
        if is_correct:
            new_ans = formatted

    updated = dict(question)
    updated["options"] = new_opts
    updated["answer"] = new_ans or new_opts[0]
    return updated


def call_llm_json_zyh(
    system_prompt: str,
    user_prompt: str,
    api_key: str = "",
    base_url: str = "",
    model: str = "",
    timeout: int = 25,
) -> dict[str, Any]:
    """调用兼容 OpenAI 接口的大模型并解析 JSON 结果，无 Key 或异常时安全返回离线标志。"""
    env_cfg = load_env_config_zyh()
    final_key = (api_key or env_cfg.get("AI_API_KEY", "")).strip()
    final_url = (base_url or env_cfg.get("AI_BASE_URL", "")).strip() or "https://open.bigmodel.cn/api/paas/v4/"
    final_model = (model or env_cfg.get("AI_MODEL", "")).strip() or "glm-4-flash"

    if not final_key:
        return {"ok": False, "mode": "offline", "error": "未配置 AI_API_KEY，已切换离线模式"}

    try:
        from openai import OpenAI

        client = OpenAI(api_key=final_key, base_url=final_url, timeout=timeout, max_retries=0)
        response = client.chat.completions.create(
            model=final_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
        )
        content = response.choices[0].message.content or ""
        parsed = extract_json_block_zyh(content)
        return {"ok": True, "mode": "ai", "data": parsed, "raw": content}
    except Exception as exc:
        LOGGER.warning("AI 大模型调用失败，降级离线模式: %s", exc)
        return {"ok": False, "mode": "offline", "error": f"AI 调用失败，已降级离线兜底：{exc}"}


def fetch_readme_snippet_zyh(url: str, timeout: int = 4) -> str:
    """尝试拉取 GitHub 或 Gitee 仓库 README 前 2500 字符摘要，失败或非代码托管链接返回空串。"""
    if not isinstance(url, str):
        return ""
    low = url.strip().lower()
    is_github = "github.com/" in low
    is_gitee = "gitee.com/" in low
    if not (is_github or is_gitee):
        return ""
    try:
        parsed = urlparse(url.strip())
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 2:
            return ""
        owner, repo = parts[0], parts[1].removesuffix(".git")
        headers = {"User-Agent": "CS-Study-Planner/1.2"}
        for branch in ("main", "master"):
            for filename in ("README.md", "README_zh.md", "readme.md"):
                if is_github:
                    raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{filename}"
                else:
                    raw_url = f"https://gitee.com/{owner}/{repo}/raw/{branch}/{filename}"
                resp = requests.get(raw_url, headers=headers, timeout=timeout)
                if resp.status_code == 200 and resp.text.strip():
                    return resp.text[:2500]
    except (requests.RequestException, ValueError, OSError) as exc:
        LOGGER.debug("拉取远程 README 失败 (%s): %s", url, exc)
    return ""


def generate_readme_guide_zyh(
    resource: dict[str, Any],
    api_key: str = "",
    base_url: str = "",
    model: str = "",
) -> dict[str, Any]:
    """为指定学习资源生成结构化中文导读，异常或无 Key 时返回定制离线导读。"""
    title = str(resource.get("title", "未命名学习资源"))
    url = str(resource.get("url", ""))
    desc = str(resource.get("description", ""))
    diff = str(resource.get("difficulty", "beginner"))
    lang = str(resource.get("language", ""))
    tags = ", ".join(resource.get("tags") or [])

    readme_text = fetch_readme_snippet_zyh(url)
    sys_prompt = (
        "你是资深工科计算机助教。请根据学习资源信息与 README 摘要，"
        "严格输出一个 JSON 对象，包含字段：audience(适合人群)、highlights(3条核心要点列表)、"
        "study_order(建议学习步骤列表)、prerequisite(前置建议)。全部使用简洁中文。"
    )
    user_prompt = (
        f"资源标题：{title}\n链接：{url}\n语言：{lang}\n难度：{diff}\n标签：{tags}\n"
        f"简介：{desc}\nREADME片段：\n{readme_text or '（暂无远程 README，请依据元信息总结）'}"
    )

    res = call_llm_json_zyh(sys_prompt, user_prompt, api_key=api_key, base_url=base_url, model=model)
    if res.get("ok") and isinstance(res.get("data"), dict):
        data = res["data"]
        highlights = data.get("highlights") or []
        steps = data.get("study_order") or []
        guide_lines = [
            f"#### {title} · AI 中文导读",
            f"- **适合人群**：{data.get('audience', '计算机及相关工科学习者')}",
            f"- **前置建议**：{data.get('prerequisite', '掌握基础语法即可开始')}",
            "- **核心亮点**：",
        ]
        for h in highlights[:4]:
            guide_lines.append(f"  - {h}")
        guide_lines.append("- **推荐学习顺序**：")
        for idx, s in enumerate(steps[:4], start=1):
            guide_lines.append(f"  {idx}. {s}")
        return {"ok": True, "mode": "ai", "guide_md": "\n".join(guide_lines), "message": "AI 实时中文导读生成成功"}

    diff_cn = {"beginner": "入门打基础阶段", "intermediate": "进阶巩固阶段", "advanced": "高阶实战阶段"}.get(
        diff, "通用学习阶段"
    )
    guide_md = "\n".join(
        [
            f"#### {title} · 结构化离线导读",
            f"- **适合阶段**：{diff_cn}（语言/载体：{lang or '综合资料'}）",
            f"- **前置建议**：建议先完成本学科前置基础节点再结合本资料实操；标签参考：`{tags or '核心资料'}`。",
            "- **核心内容提炼**：",
            f"  - {desc or '聚焦核心概念梳理与典型工程示例。'}",
            "  - 适合配合本系统「动态学习规划」安排 1~2 小时专题精读并做随堂自测。",
            "- **推荐三步学法**：",
            "  1. 先通读目录与核心章节，标记不熟悉的概念；",
            "  2. 动手复现至少 1 个最小示例或练习题，避免只看不敲；",
            "  3. 学完后回到「AI 刷题与错题本」检验掌握度，让 SM-2 曲线安排后续复习。",
        ]
    )
    return {
        "ok": True,
        "mode": "offline",
        "guide_md": guide_md,
        "message": res.get("error", "未配置 AI Key，已生成离线结构化导读"),
    }


def normalize_roadmap_nodes_zyh(subject: str, raw_nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """清洗并校验路线节点，确保 100% 满足 save_knowledge_nodes_lz 的字段与无环要求。"""
    clean_nodes: list[dict[str, Any]] = []
    seen_names: list[str] = []
    for idx, item in enumerate(raw_nodes[:8]):
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        if not name or name in seen_names:
            continue
        desc = str(item.get("description", "")).strip() or f"{subject}：掌握{name}的核心原理与实践"
        raw_prereqs = item.get("prerequisites") or []
        if not isinstance(raw_prereqs, list):
            raw_prereqs = []
        prereqs = [str(p).strip() for p in raw_prereqs if str(p).strip() in seen_names]
        if not prereqs and seen_names and idx > 0:
            prereqs = [seen_names[-1]]

        try:
            hours = float(item.get("estimated_hours", 1.5))
        except (TypeError, ValueError):
            hours = 1.5
        hours = round(min(6.0, max(0.5, hours)), 1)

        try:
            diff = int(item.get("difficulty", min(5, idx + 1)))
        except (TypeError, ValueError):
            diff = min(5, idx + 1)
        diff = min(5, max(1, diff))

        clean_nodes.append(
            {
                "subject": subject,
                "name": name,
                "description": desc,
                "prerequisites": prereqs,
                "estimated_hours": hours,
                "difficulty": diff,
                "status": "pending",
                "ef": 2.5,
                "interval_days": 1,
                "repetitions": 0,
                "last_score": 0.0,
                "last_reviewed_at": "",
                "next_review_date": "",
            }
        )
        seen_names.append(name)
    return clean_nodes


def get_roadmap_presets_zyh() -> dict[str, dict[str, Any]]:
    """返回内置 5 大高频计算机专业课程的 DAG 拓扑路线模板，离线也可直接生成高质量路线。"""
    return {
        "计算机网络": {
            "goal": "系统掌握 TCP/IP 协议栈、HTTP/HTTPS 与 Socket 网络编程实战",
            "nodes": [
                ("网络分层与协议栈", "掌握 OSI 七层与 TCP/IP 四层模型的数据封装、复用与分用流程", [], 1.5, 1),
                ("数据链路与ARP", "理解以太网成帧、CRC 校验、交换机自学习与 ARP 地址解析协议", ["网络分层与协议栈"], 2.0, 2),
                ("IP寻址与路由转发", "掌握 CIDR 子网划分、最长前缀匹配、TTL 与 ICMP 诊断机制", ["数据链路与ARP"], 2.5, 3),
                ("TCP可靠传输与拥塞控制", "精通三次握手、四次挥手 2MSL、滑动窗口与慢开始拥塞控制", ["IP寻址与路由转发"], 3.0, 4),
                ("HTTP与HTTPS安全通信", "掌握 HTTP 幂等性、缓存协商(304)与 TLS 混合加密握手原理", ["TCP可靠传输与拥塞控制"], 2.0, 3),
                ("DNS与Socket编程实战", "掌握 DNS 递归迭代解析与 Python Socket 并发通信与粘包处理", ["HTTP与HTTPS安全通信"], 2.5, 4),
            ],
        },
        "操作系统": {
            "goal": "掌握进程调度、并发同步、虚拟内存与 Linux 系统调用机制",
            "nodes": [
                ("进程与线程模型", "区分进程资源分配与线程调度边界、状态转换及 CPython GIL 影响", [], 1.5, 1),
                ("CPU调度算法", "对比 FCFS、SJF、时间片轮转(RR)与多级反馈队列(MLFQ)优劣", ["进程与线程模型"], 2.0, 2),
                ("并发同步与死锁", "精通互斥锁、信号量 PV 操作、死锁四必要条件与银行家避免算法", ["CPU调度算法"], 3.0, 4),
                ("虚拟内存与页面置换", "掌握多级页表、TLB 快表、LRU/FIFO 置换与系统抖动成因", ["进程与线程模型"], 2.5, 4),
                ("文件系统与磁盘IO", "理解 Linux inode 与目录项分离、软硬链接差异与 SCAN 磁盘调度", ["虚拟内存与页面置换"], 2.0, 3),
                ("Linux系统调用与实战", "掌握用户态/内核态切换、fork 写时复制(COW)与 epoll I/O 多路复用", ["并发同步与死锁", "文件系统与磁盘IO"], 3.0, 5),
            ],
        },
        "算法与竞赛": {
            "goal": "攻克高频笔试与竞赛核心模板，具备独立建模与复杂度分析能力",
            "nodes": [
                ("二分与双指针技巧", "掌握整数/实数二分边界模板、滑动窗口与同向双指针优化", [], 2.0, 2),
                ("前缀和与差分数组", "利用一维/二维前缀和与差分将区间查询修改降至 O(1)", ["二分与双指针技巧"], 1.5, 2),
                ("DFS与BFS搜索剪枝", "精通回溯全排列、状态去重、最短路 BFS 与可行性剪枝", ["二分与双指针技巧"], 2.5, 3),
                ("贪心与并查集", "掌握区间调度贪心证明与带路径压缩的并查集连通块维护", ["DFS与BFS搜索剪枝"], 2.0, 3),
                ("动态规划经典模型", "攻克 0-1/完全背包、最长上升子序列(LIS)与区间/状态机 DP", ["贪心与并查集"], 3.5, 5),
                ("图论最短路与最小生成树", "精通 Dijkstra 堆优化、Kahn 拓扑排序与 Kruskal 最小生成树", ["动态规划经典模型"], 3.0, 5),
            ],
        },
        "PyTorch深度学习": {
            "goal": "从张量自动微分到搭建训练完整神经网络与迁移学习微调",
            "nodes": [
                ("Tensor张量与自动微分", "掌握张量广播、GPU 迁移与 Autograd 动态计算图梯度反传", [], 1.5, 1),
                ("Dataset与数据加载管道", "编写自定义 Dataset、DataLoader 批处理与图像/文本增强", ["Tensor张量与自动微分"], 2.0, 2),
                ("神经网络模块化构建", "使用 nn.Module 搭建 MLP/CNN、损失函数与 AdamW 优化器", ["Dataset与数据加载管道"], 2.5, 3),
                ("训练循环与正则防过拟合", "掌握学习率调度、Dropout、BatchNorm 与早停验证集监控", ["神经网络模块化构建"], 2.5, 3),
                ("Transformer与注意力机制", "理解自注意力缩放点积、多头注意力与位置编码核心实现", ["训练循环与正则防过拟合"], 3.0, 4),
                ("预训练模型微调与部署", "完成 HuggingFace/ONNX 迁移学习微调与推理加速实战", ["Transformer与注意力机制"], 3.0, 5),
            ],
        },
        "Linux与Docker": {
            "goal": "具备服务器日常运维、Shell 自动化与容器化一键部署能力",
            "nodes": [
                ("Linux目录与权限管理", "熟练使用文件系统命令、chmod/chown 权限模型与软硬链接", [], 1.5, 1),
                ("文本三剑客与管道流", "掌握 grep、sed、awk 文本过滤分析与重定向管道组合", ["Linux目录与权限管理"], 2.0, 2),
                ("进程服务与网络排错", "使用 ps/top/ss/curl/journalctl 定位端口占用与系统瓶颈", ["文本三剑客与管道流"], 2.0, 3),
                ("Shell脚本自动化", "编写带参数校验、循环与日志落盘的定时巡检与备份脚本", ["进程服务与网络排错"], 2.0, 3),
                ("Docker镜像与Dockerfile", "理解分层镜像、多阶段构建、数据卷持久化与容器网络", ["Shell脚本自动化"], 2.5, 4),
                ("Compose多容器编排部署", "使用 docker-compose 编排 Web + 数据库服务并上线健康检查", ["Docker镜像与Dockerfile"], 2.5, 4),
            ],
        },
    }


def generate_learning_roadmap_zyh(
    subject: str,
    goal: str = "",
    api_key: str = "",
    base_url: str = "",
    model: str = "",
) -> dict[str, Any]:
    """为任意计算机学习主题生成 6 个带前置依赖的知识点路线，无 Key 时优先匹配专业学科模板。"""
    subj = subject.strip() or "计算机综合技能"
    goal_txt = goal.strip() or "系统掌握核心原理并完成工程实践"

    sys_prompt = (
        "你是工科计算机课程规划专家。请根据学习主题生成 6 个循序渐进、具有前置依赖关系的知识点。"
        "严格输出 JSON 数组，每个元素包含：name(字符串), description(字符串), "
        "prerequisites(前置知识点名称字符串数组，首节点为空[]), estimated_hours(0.5~5.0浮点数), difficulty(1~5整数)。"
    )
    user_prompt = f"学科主题：{subj}\n学习目标：{goal_txt}\n请输出 6 个知识点 JSON 数组。"

    res = call_llm_json_zyh(sys_prompt, user_prompt, api_key=api_key, base_url=base_url, model=model)
    if res.get("ok") and isinstance(res.get("data"), list):
        normalized = normalize_roadmap_nodes_zyh(subj, res["data"])
        if len(normalized) >= 3:
            return {"ok": True, "mode": "ai", "nodes": normalized, "message": f"AI 已生成《{subj}》{len(normalized)} 个路线节点"}

    presets = get_roadmap_presets_zyh()
    matched_preset = presets.get(subj)
    if matched_preset is None:
        for p_key, p_val in presets.items():
            if p_key in subj or subj in p_key:
                matched_preset = p_val
                break

    if matched_preset is not None:
        raw_preset = [
            {
                "name": t[0],
                "description": t[1],
                "prerequisites": list(t[2]),
                "estimated_hours": t[3],
                "difficulty": t[4],
            }
            for t in matched_preset["nodes"]
        ]
        normalized_preset = normalize_roadmap_nodes_zyh(subj, raw_preset)
        return {
            "ok": True,
            "mode": "offline",
            "nodes": normalized_preset,
            "message": f"已采用内置《{subj}》专业课程 DAG 拓扑模板（共 {len(normalized_preset)} 个核心节点）",
        }

    offline_templates = [
        ("核心概念与环境搭建", f"理解{subj}的基本概念、应用场景并完成开发环境配置", [], 1.5, 1),
        ("基础语法与核心模型", f"掌握{subj}最核心的基础构件、规则与常见操作", ["核心概念与环境搭建"], 2.0, 2),
        ("关键机制与内部原理", f"深入理解{subj}的核心运行机制、流程控制与底层逻辑", ["基础语法与核心模型"], 2.5, 3),
        ("典型问题与常见陷阱", f"针对{subj}高频易错点开展专项排错与边界分析", ["关键机制与内部原理"], 2.0, 3),
        ("性能优化与工程规范", f"掌握{subj}性能调优策略、模块化组织与异常处理", ["典型问题与常见陷阱"], 2.5, 4),
        ("综合实战与项目落地", f"围绕“{goal_txt}”完成端到端实战项目与复盘", ["性能优化与工程规范"], 3.5, 5),
    ]
    raw_fallback = [
        {
            "name": f"{subj}·{t[0]}" if len(subj) <= 8 else t[0],
            "description": t[1],
            "prerequisites": [f"{subj}·{p}" if len(subj) <= 8 else p for p in t[2]],
            "estimated_hours": t[3],
            "difficulty": t[4],
        }
        for t in offline_templates
    ]
    normalized_offline = normalize_roadmap_nodes_zyh(subj, raw_fallback)
    return {
        "ok": True,
        "mode": "offline",
        "nodes": normalized_offline,
        "message": res.get("error", f"已离线生成《{subj}》{len(normalized_offline)} 个工科标准路线节点"),
    }


def generate_node_quiz_zyh(
    subject: str,
    node_name: str,
    node_desc: str = "",
    num_questions: int = 3,
    api_key: str = "",
    base_url: str = "",
    model: str = "",
) -> dict[str, Any]:
    """为指定知识点生成 4 选 1 单选题并洗牌选项位置，无 Key 时自动切换真实专业离线题库。"""
    count = max(1, min(5, int(num_questions)))
    sys_prompt = (
        "你是计算机专业课程命题教师。请围绕指定知识点出单选题。"
        "严格输出 JSON 数组，每题包含：question(题干), options(4个选项字符串数组，带A./B./C./D.前缀), "
        "answer(必须与options中某一项完全一致), explanation(简明解析)。注意不要把正确答案都放在 A。"
    )
    user_prompt = f"学科：{subject}\n知识点：{node_name}\n说明：{node_desc}\n请出 {count} 道有区分度的工科单选题。"

    res = call_llm_json_zyh(sys_prompt, user_prompt, api_key=api_key, base_url=base_url, model=model)
    valid_qs: list[dict[str, Any]] = []
    if res.get("ok") and isinstance(res.get("data"), list):
        for idx, q in enumerate(res["data"], start=1):
            if not isinstance(q, dict):
                continue
            opts = q.get("options")
            ans = q.get("answer")
            if isinstance(opts, list) and len(opts) >= 2 and ans in opts and q.get("question"):
                shuffled = shuffle_quiz_options_zyh(
                    {
                        "id": idx,
                        "question": str(q["question"]),
                        "options": [str(o) for o in opts],
                        "answer": str(ans),
                        "explanation": str(q.get("explanation", "请结合知识点原理复盘本题。")),
                    }
                )
                valid_qs.append(shuffled)
        if valid_qs:
            return {"ok": True, "mode": "ai", "questions": valid_qs[:count], "message": "AI 出题成功（选项已随机洗牌）"}

    offline_qs = get_mock_sample_questions_zyh(node_name, subject=subject)[:count]
    shuffled_offline = [
        shuffle_quiz_options_zyh(q, seed_key=f"{subject}:{node_name}:{q['id']}")
        for q in offline_qs
    ]
    return {
        "ok": True,
        "mode": "offline",
        "questions": shuffled_offline,
        "message": res.get("error", "已切换本地工科专业题库"),
    }


def test_ai_connection_zyh(api_key: str, base_url: str, model: str) -> dict[str, Any]:
    """测试当前大模型 API 配置是否可正常连通；留空 api_key 时自动使用本地 .env 密钥测试。"""
    env_cfg = load_env_config_zyh()
    effective_key = api_key.strip() or env_cfg.get("AI_API_KEY", "").strip()
    if not effective_key:
        return {"ok": False, "message": "请先填写 AI_API_KEY（或在本地 .env 中配置）后再测试连接。"}
    res = call_llm_json_zyh(
        "你是连通性测试助手，请严格返回 JSON：{\"status\":\"ok\"}",
        "请回复 {\"status\":\"ok\"}",
        api_key=effective_key,
        base_url=base_url,
        model=model,
        timeout=12,
    )
    if res.get("ok"):
        return {"ok": True, "message": f"连接成功！模型 {model} 响应正常。"}
    return {"ok": False, "message": str(res.get("error", "连接失败"))}


def explain_wrong_question_zyh(
    subject: str,
    node_name: str,
    wrong_item: dict[str, Any],
    api_key: str = "",
    base_url: str = "",
    model: str = "",
) -> dict[str, Any]:
    """针对单道错题生成 AI 错因剖析、核心口诀与 1 道举一反三变式题，无 Key 时自动离线兜底。"""
    q_text = str(wrong_item.get("question", "")).strip()
    user_ans = str(wrong_item.get("your_answer") or wrong_item.get("answer") or "未记录").strip()
    correct_ans = str(wrong_item.get("correct_answer", "")).strip()
    base_exp = str(wrong_item.get("explanation", "")).strip()

    sys_prompt = (
        "你是资深计算机学科辅导老师。请针对学生做错的单选题输出 JSON 对象，严格包含字段："
        "root_cause(为什么容易选错的简明分析)、"
        "key_concept(核心原理与记忆口诀)、"
        "variant_question(对象，包含 question, options[4个带A./B./C./D.前缀的选项], answer[必须与options中某一项完全一致], explanation)。"
        "全部使用简洁中文。"
    )
    user_prompt = (
        f"学科：{subject}\n知识点：{node_name}\n原题：{q_text}\n"
        f"学生误选：{user_ans}\n正确答案：{correct_ans}\n原解析：{base_exp or '无'}"
    )
    res = call_llm_json_zyh(sys_prompt, user_prompt, api_key=api_key, base_url=base_url, model=model)
    if res.get("ok") and isinstance(res.get("data"), dict):
        data = res["data"]
        root_cause = str(data.get("root_cause", "")).strip()
        key_concept = str(data.get("key_concept", "")).strip()
        vq_raw = data.get("variant_question")
        variant: dict[str, Any] | None = None
        if isinstance(vq_raw, dict):
            opts = vq_raw.get("options")
            ans = vq_raw.get("answer")
            if isinstance(opts, list) and len(opts) >= 2 and ans in opts and vq_raw.get("question"):
                variant = shuffle_quiz_options_zyh(
                    {
                        "id": 1,
                        "question": str(vq_raw["question"]),
                        "options": [str(o) for o in opts],
                        "answer": str(ans),
                        "explanation": str(vq_raw.get("explanation", "请结合核心原理复盘变式题。")),
                    },
                    seed_key=f"var:{subject}:{node_name}:{q_text[:24]}",
                )
        if root_cause or key_concept:
            return {
                "ok": True,
                "mode": "ai",
                "root_cause": root_cause or f"易混淆「{user_ans}」与「{correct_ans}」的边界条件。",
                "key_concept": key_concept or (base_exp or f"围绕「{node_name}」核心定义与典型反例记忆。"),
                "variant_question": variant,
                "message": "AI 深度剖析与举一反三变式题生成成功",
            }

    bank_qs = get_mock_sample_questions_zyh(node_name, subject=subject)
    alt_q = next((q for q in bank_qs if str(q.get("question", "")).strip() != q_text), None)
    if alt_q is not None:
        alt_q = shuffle_quiz_options_zyh(dict(alt_q), seed_key=f"offline_var:{subject}:{node_name}:{q_text[:20]}")

    return {
        "ok": True,
        "mode": "offline",
        "root_cause": (
            f"你在本题选择了「{user_ans}」，而正确结论为「{correct_ans}」。"
            "常见失分原因是忽略了前置约束或把相似概念的适用条件混淆。"
        ),
        "key_concept": base_exp or f"回顾「{node_name}」的核心定义、典型复杂度/语法规则与常见反例。",
        "variant_question": alt_q,
        "message": res.get("error", "已生成离线错因剖析与同类巩固题"),
    }


def get_ai_provider_presets_zyh() -> dict[str, dict[str, str]]:
    """返回主流 OpenAI 兼容大模型服务商一键配置预设，便于快速切换模型后端。"""
    return {
        "智谱 GLM": {
            "base_url": "https://open.bigmodel.cn/api/paas/v4/",
            "model": "glm-4-flash",
            "hint": "智谱开放平台，glm-4-flash 响应快且支持免费额度",
        },
        "DeepSeek": {
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "hint": "DeepSeek 官方兼容接口，擅长代码与算法推理解析",
        },
        "通义千问": {
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "model": "qwen-plus",
            "hint": "阿里云百炼 OpenAI 兼容端点，中文工科理解均衡",
        },
        "Moonshot Kimi": {
            "base_url": "https://api.moonshot.cn/v1",
            "model": "moonshot-v1-8k",
            "hint": "月之暗面长上下文模型，适合文档总结与概念拆解",
        },
        "本地 Ollama": {
            "base_url": "http://127.0.0.1:11434/v1",
            "model": "qwen2.5:7b",
            "hint": "本机局域网私有部署，无需外网 Key 即可零成本运行",
        },
    }


def build_study_context_summary_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    due_nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
) -> str:
    """将当前学科知识图谱、高危遗忘节点与高频错题提炼为结构化上下文，赋能 AI 学习教练。"""
    total = len(nodes)
    mastered = [str(n.get("name", "")) for n in nodes if n.get("status") == "mastered"]
    weak = [str(n.get("name", "")) for n in nodes if n.get("status") == "weak"]
    learning = [str(n.get("name", "")) for n in nodes if n.get("status") == "learning"]
    pending = [str(n.get("name", "")) for n in nodes if n.get("status") == "pending"]

    due_lines = [
        f"{d.get('name', '')}(保留率{d.get('current_retention', 0)}%, 下次复习{d.get('next_review_date') or '-'})"
        for d in (due_nodes or [])[:4]
    ]
    recent_wrongs: list[str] = []
    for rec in (quiz_history or [])[:6]:
        r_node = str(rec.get("node_name", ""))
        for w in (rec.get("wrong_details") or [])[:2]:
            q_s = str(w.get("question", "")).strip()
            if q_s:
                recent_wrongs.append(f"[{r_node}] {q_s[:60]}（正解：{str(w.get('correct_answer', ''))[:32]}）")
        if len(recent_wrongs) >= 4:
            break

    return "\n".join(
        [
            f"当前学习学科：《{subject}》（共 {total} 个知识点）",
            f"- 已掌握({len(mastered)})：{'、'.join(mastered) or '暂无'}",
            f"- 薄弱待补({len(weak)})：{'、'.join(weak) or '暂无'}",
            f"- 学习中({len(learning)})：{'、'.join(learning) or '暂无'}",
            f"- 未开始({len(pending)})：{'、'.join(pending[:5]) or '暂无'}",
            f"- 高危/到期复习：{'；'.join(due_lines) or '当前记忆状态健康'}",
            f"- 近期典型错题：{'；'.join(recent_wrongs) or '暂无错题记录'}",
        ]
    )


def stream_ai_tutor_reply_zyh(
    user_message: str,
    subject: str,
    nodes: list[dict[str, Any]],
    due_nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    chat_history: list[dict[str, str]] | None = None,
    api_key: str = "",
    base_url: str = "",
    model: str = "",
) -> tuple[str, Iterator[str]]:
    """流式生成学情感知 AI 学习教练回复；未配置密钥或网络异常时自动切换基于真实学情的离线流式诊断。"""
    context_text = build_study_context_summary_zyh(subject, nodes, due_nodes, quiz_history)
    env_cfg = load_env_config_zyh()
    final_key = (api_key or env_cfg.get("AI_API_KEY", "")).strip()
    final_url = (base_url or env_cfg.get("AI_BASE_URL", "")).strip() or "https://open.bigmodel.cn/api/paas/v4/"
    final_model = (model or env_cfg.get("AI_MODEL", "")).strip() or "glm-4-flash"

    def build_offline_reply_zyh() -> str:
        """结合当前学科 SQLite 真实节点与错题数据构造个性化离线学习建议。"""
        q_clean = user_message.strip()
        weak_nodes = [n for n in nodes if n.get("status") == "weak"]
        next_node = (
            due_nodes[0]
            if due_nodes
            else (weak_nodes[0] if weak_nodes else next((n for n in nodes if n.get("status") != "mastered"), None))
        )
        focus_name = str(next_node.get("name", "核心基础")) if next_node else "综合实战"
        focus_desc = str(next_node.get("description", "")) if next_node else ""
        focus_pre = "、".join(next_node.get("prerequisites") or []) if next_node else ""
        wrong_count = sum(len(r.get("wrong_details") or []) for r in (quiz_history or []))

        parts = [
            f"### 📘《{subject}》离线学情教练诊断",
            f"已基于本地 SQLite 实时学情，针对你的提问 **「{q_clean[:48]}」** 生成专属行动建议：\n",
            "#### 1. 当前核心定位",
            f"- **最优先攻克节点**：`{focus_name}`"
            + (f"（前置依赖：`{focus_pre}`）" if focus_pre else "（基础起始节点，可直接推进）"),
        ]
        if focus_desc:
            parts.append(f"- **考核要点**：{focus_desc}")
        if due_nodes:
            due_str = "、".join(f"**{d.get('name')}**({d.get('current_retention')}%)" for d in due_nodes[:3])
            parts.append(f"- **记忆衰退预警**：{due_str} 已接近或跌破 70% 记忆警戒线，需优先复习。")
        parts.extend(
            [
                "",
                "#### 2. 推荐 45 分钟高效复习节奏",
                f"1. **前 15 分钟（费曼复述）**：不看资料，尝试口述或手写 `{focus_name}` 的核心定义、边界条件与 1 个反例；",
                f"2. **中间 20 分钟（靶向刷题）**：切到本页「在线自测」或「闪卡速记」完成 `{focus_name}` 自测（当前累计历史错题 {wrong_count} 道）；",
                "3. **最后 10 分钟（SM-2 闭环）**：提交答卷触发间隔重算，并在「动态学习规划」中查看自动生成的次日日程。",
                "",
                "> 💡 提示：当前为离线规则助教模式；在「报告导出与设置」配置大模型 API Key（或本地 Ollama）后即可解锁深度自由追问与代码逐行辅导。",
            ]
        )
        return "\n".join(parts)

    def offline_gen_zyh() -> Iterator[str]:
        """将离线学情诊断按段落流式输出，保持与在线大模型一致的顺滑阅读体验。"""
        text = build_offline_reply_zyh()
        for line in text.splitlines(keepends=True):
            yield line

    if not final_key:
        return "offline", offline_gen_zyh()

    sys_prompt = (
        "你是 CS-Planner 工科计算机智能学习教练（熟悉数据结构、Python、MySQL、计网、操作系统与 SM-2 记忆曲线）。"
        "请结合下方学生的真实学习数据给出简洁、精准、可立刻执行的中文回答（支持 Markdown 列表与精简代码块，避免空洞套话）：\n\n"
        f"{context_text}"
    )
    messages: list[dict[str, str]] = [{"role": "system", "content": sys_prompt}]
    for m in (chat_history or [])[-6:]:
        role = m.get("role", "")
        content = str(m.get("content", "")).strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:1200]})
    messages.append({"role": "user", "content": user_message.strip()})

    try:
        from openai import OpenAI

        client = OpenAI(api_key=final_key, base_url=final_url, timeout=18, max_retries=0)
        stream = client.chat.completions.create(
            model=final_model,
            messages=messages,
            temperature=0.4,
            stream=True,
        )

        def online_gen_zyh() -> Iterator[str]:
            """逐块产出大模型 SSE 增量文本，若流中断则自动平滑追加离线提示。"""
            yielded_any = False
            try:
                for chunk in stream:
                    choices = getattr(chunk, "choices", None) or []
                    if not choices:
                        continue
                    delta = getattr(choices[0], "delta", None)
                    piece = getattr(delta, "content", None) if delta is not None else None
                    if piece:
                        yielded_any = True
                        yield piece
            except Exception as exc:
                LOGGER.warning("AI 流式对话中断: %s", exc)
                if not yielded_any:
                    yield from offline_gen_zyh()
                else:
                    yield "\n\n> ⚠️ 网络流式传输中断，以上为已接收内容。"

        return "ai", online_gen_zyh()
    except Exception as exc:
        LOGGER.warning("启动 AI 流式助教失败，自动切换离线学情教练: %s", exc)
        return "offline", offline_gen_zyh()
