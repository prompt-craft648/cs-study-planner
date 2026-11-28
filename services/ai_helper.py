# -*- coding: utf-8 -*-
"""
AI 助学服务层（赵殷昊维护）。
提供环境变量读取、GitHub README 中文导读、任意计算机学科路线生成、
知识点 AI 出题与 API 连通测试；在未配置 API Key 或网络异常时，
全部能力均自动降级为高质量本地离线兜底方案，确保系统与演示零崩溃。
所有自定义函数严格以 _zyh 结尾。
"""

import json
import os
import re
from typing import Any
from urllib.parse import urlparse

import requests


def load_env_config_zyh(env_path: str = ".env") -> dict[str, str]:
    """安全读取环境变量及本地 .env 文件中的 AI 与 GitHub 配置。"""
    keys = ("AI_API_KEY", "AI_BASE_URL", "AI_MODEL", "GITHUB_TOKEN")
    config = {
        "AI_API_KEY": os.environ.get("AI_API_KEY", "").strip(),
        "AI_BASE_URL": os.environ.get("AI_BASE_URL", "").strip() or "https://api.deepseek.com/v1",
        "AI_MODEL": os.environ.get("AI_MODEL", "").strip() or "deepseek-chat",
        "GITHUB_TOKEN": os.environ.get("GITHUB_TOKEN", "").strip(),
    }

    try:
        if env_path and os.path.isfile(env_path):
            with open(env_path, "r", encoding="utf-8") as stream:
                for raw_line in stream:
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k in keys and v and not os.environ.get(k):
                        config[k] = v
    except OSError:
        pass
    return config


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
    final_url = (base_url or env_cfg.get("AI_BASE_URL", "")).strip() or "https://api.deepseek.com/v1"
    final_model = (model or env_cfg.get("AI_MODEL", "")).strip() or "deepseek-chat"

    if not final_key:
        return {"ok": False, "mode": "offline", "error": "未配置 AI_API_KEY，已切换离线模式"}

    try:
        from openai import OpenAI

        client = OpenAI(api_key=final_key, base_url=final_url, timeout=timeout)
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
        return {"ok": False, "mode": "offline", "error": f"AI 调用失败，已降级离线兜底：{exc}"}


def fetch_readme_snippet_zyh(url: str, timeout: int = 4) -> str:
    """尝试拉取 GitHub 仓库 README 前 2500 字符摘要，失败或非 GitHub 链接返回空串。"""
    if not isinstance(url, str) or "github.com/" not in url.lower():
        return ""
    try:
        parsed = urlparse(url.strip())
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 2:
            return ""
        owner, repo = parts[0], parts[1].removesuffix(".git")
        headers = {"User-Agent": "CS-Study-Planner/1.0"}
        for branch in ("main", "master"):
            for filename in ("README.md", "README_zh.md", "readme.md"):
                raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{filename}"
                resp = requests.get(raw_url, headers=headers, timeout=timeout)
                if resp.status_code == 200 and resp.text.strip():
                    return resp.text[:2500]
    except Exception:
        pass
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

    # 高质量离线结构化兜底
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
        # 严格只允许引用排在前面的已存在节点，天然保证无环 DAG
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


def generate_learning_roadmap_zyh(
    subject: str,
    goal: str = "",
    api_key: str = "",
    base_url: str = "",
    model: str = "",
) -> dict[str, Any]:
    """为任意计算机学习主题生成 6 个带前置依赖的知识点路线，无 Key 时自动离线生成。"""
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

    # 离线工科通用 6 阶段路线生成兜底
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
    """为指定知识点生成 4 选 1 单选题，自动校验答案有效性并在无 Key 时切换离线题库。"""
    count = max(1, min(5, int(num_questions)))
    sys_prompt = (
        "你是计算机专业课程命题教师。请围绕指定知识点出单选题。"
        "严格输出 JSON 数组，每题包含：question(题干), options(4个选项字符串数组，带A./B./C./D.前缀), "
        "answer(必须与options中某一项完全一致), explanation(简明解析)。"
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
                valid_qs.append(
                    {
                        "id": idx,
                        "question": str(q["question"]),
                        "options": [str(o) for o in opts],
                        "answer": str(ans),
                        "explanation": str(q.get("explanation", "请结合知识点原理复盘本题。")),
                    }
                )
        if valid_qs:
            return {"ok": True, "mode": "ai", "questions": valid_qs[:count], "message": "AI 出题成功"}

    # 离线精选计算思维 + 知识点定制兜底题库
    fallback_pool = [
        {
            "question": f"在学习【{subject} - {node_name}】时，若某前置知识点仍未掌握就强行跳学，最可能导致什么后果？",
            "options": [
                "A. 概念断层且实战频繁报错，学习效率大幅下降",
                "B. 编译器会自动补全所有缺失的前置知识",
                "C. 记忆保留率会永久维持在 100%",
                "D. 无需做任何调试即可一次性写出高并发系统",
            ],
            "answer": "A. 概念断层且实战频繁报错，学习效率大幅下降",
            "explanation": "工科知识体系存在强前置依赖，本系统正是通过拓扑排序防止盲目跳学。",
        },
        {
            "question": f"针对【{node_name}】进行课后巩固时，结合改进 SM-2 艾宾浩斯遗忘曲线最合理的策略是？",
            "options": [
                "A. 固定死背 1、2、4 天后彻底丢弃",
                "B. 高分掌握则拉长复习间隔，低分薄弱则重置间隔并触发补弱",
                "C. 只复习已经完全精通的内容",
                "D. 每天重复做同一道最简单的题",
            ],
            "answer": "B. 高分掌握则拉长复习间隔，低分薄弱则重置间隔并触发补弱",
            "explanation": "自适应间隔重复算法会根据熟练度因子动态缩放下次复习间隔。",
        },
        {
            "question": f"在工程代码或实验验证【{node_name}】相关功能时，以下哪种习惯最符合软件工程规范？",
            "options": [
                "A. 所有逻辑全写进同一个函数里且不写异常处理",
                "B. 按职责拆分模块与函数，补充清晰注释并对边界输入做异常捕获",
                "C. 把敏感 API Key 直接硬编码上传到公开 Git 仓库",
                "D. 从不编写自测用例直接交付",
            ],
            "answer": "B. 按职责拆分模块与函数，补充清晰注释并对边界输入做异常捕获",
            "explanation": "模块化设计、完整注释与健壮异常处理是高质量工程项目的核心指标。",
        },
        {
            "question": f"在复习【{node_name}】并排查外部开源仓库资料时，如何避免网络异常影响学习或演示？",
            "options": [
                "A. 断网时直接让程序崩溃退出",
                "B. 对网络请求设置超时并在失败时自动降级读取本地 SQLite 缓存",
                "C. 要求用户每次手动改源码",
                "D. 删除所有外部资源模块",
            ],
            "answer": "B. 对网络请求设置超时并在失败时自动降级读取本地 SQLite 缓存",
            "explanation": "本地缓存降级兜底可显著提升系统在弱网环境下的可用性与稳定性。",
        },
    ]
    selected_qs = []
    for idx, item in enumerate(fallback_pool[:count], start=1):
        row = dict(item)
        row["id"] = idx
        selected_qs.append(row)
    return {
        "ok": True,
        "mode": "offline",
        "questions": selected_qs,
        "message": res.get("error", "已使用离线题库生成测试题"),
    }


def test_ai_connection_zyh(api_key: str, base_url: str, model: str) -> dict[str, Any]:
    """测试当前填写的大模型 API 配置是否可正常连通。"""
    if not api_key.strip():
        return {"ok": False, "message": "请先填写 AI_API_KEY 再测试连接。"}
    res = call_llm_json_zyh(
        "你是连通性测试助手，请严格返回 JSON：{\"status\":\"ok\"}",
        "请回复 {\"status\":\"ok\"}",
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout=12,
    )
    if res.get("ok"):
        return {"ok": True, "message": f"连接成功！模型 {model} 响应正常。"}
    return {"ok": False, "message": str(res.get("error", "连接失败"))}
