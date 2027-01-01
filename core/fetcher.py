"""GitHub/Gitee 双源并发检索、质量评分、离线缓存与语义学情推荐。"""

import json
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    requests = None

from .database import (
    DEFAULT_DB,
    SEED_FILE,
    get_knowledge_nodes_lz,
    get_resources_by_urls_lz,
    get_resources_lz,
    init_db_lz,
    save_resources_lz,
)

# 按文件 mtime 缓存静态种子资源，避免每次检索重复解析磁盘 JSON。
_SEED_CACHE = (None, [])


def load_env_token_lz(env_key, token=''):
    """依次读取显式参数、环境变量与项目 .env 中的指定密钥，不打印、不落盘。"""
    if isinstance(token, str) and token.strip():
        return token.strip()
    configured = os.environ.get(env_key, '').strip()
    if configured:
        return configured
    path = os.path.join(os.path.dirname(__file__), '..', '.env')
    try:
        with open(path, encoding='utf-8-sig') as stream:
            for line in stream:
                stripped = line.strip()
                if not stripped or stripped.startswith('#'):
                    continue
                key, separator, value = stripped.partition('=')
                if separator and key.strip() == env_key:
                    return value.strip().strip('"\'')
    except (OSError, UnicodeError):
        pass
    return ''


def load_github_token_lz(token=''):
    """依次读取显式参数、环境变量和项目 .env；不打印、不持久化密钥。"""
    return load_env_token_lz('GITHUB_TOKEN', token)


def load_gitee_token_lz(token=''):
    """读取显式参数、环境或项目 .env 的 Gitee 密钥，不输出或持久化。"""
    return load_env_token_lz('GITEE_TOKEN', token)


def normalize_limit_lz(value, default=12):
    """将请求数量限制在 1 至 100，非法输入使用默认值。"""
    try:
        return max(1, min(100, int(value)))
    except (TypeError, ValueError, OverflowError):
        return default


def extract_search_tokens_lz(text):
    """提取英文词元与中文二字切片，提升中文无空格关键词的匹配精度。"""
    if not isinstance(text, str) or not text.strip():
        return set()
    terms = re.findall(r'[a-z0-9]+|[\u4e00-\u9fff]+', text.casefold())
    tokens = set(terms)
    for term in terms:
        if len(term) > 2 and any('\u4e00' <= char <= '\u9fff' for char in term):
            tokens.update(term[i:i + 2] for i in range(len(term) - 1))
    return tokens


def load_seed_resources_lz():
    """按文件修改时间缓存读取静态种子文件，返回浅拷贝列表避免调用方污染。"""
    global _SEED_CACHE
    try:
        mtime = os.path.getmtime(SEED_FILE)
        cached_mtime, cached_items = _SEED_CACHE
        if cached_mtime != mtime:
            with open(SEED_FILE, encoding='utf-8') as stream:
                seed = json.load(stream)
            cached_items = [item for item in seed if isinstance(item, dict)] if isinstance(seed, list) else []
            _SEED_CACHE = (mtime, cached_items)
        return [dict(item) for item in cached_items]
    except (OSError, ValueError, TypeError):
        return []


def score_resource_quality_lz(item, keyword):
    """以热度 40 分、180 天活跃度 25 分和关键词语义匹配 35 分评分。"""
    if not isinstance(item, dict):
        return 0.0
    if is_spam_description_lz(item.get('description', '')):
        return 0.0
    try:
        stars = max(0, int(item.get('stargazers_count', item.get('stars', 0)) or 0))
        popularity = min(1, math.log1p(stars) / math.log1p(100000))
    except (ValueError, TypeError, OverflowError):
        popularity = 0
    activity = 0
    try:
        stamp = item.get('pushed_at') or item.get('updated_at') or ''
        updated = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
        updated = updated.replace(tzinfo=timezone.utc) if updated.tzinfo is None else updated
        days = max(0, (datetime.now(timezone.utc) - updated).days)
        activity = max(0, 1 - days / 180)
    except (ValueError, TypeError, AttributeError, OverflowError):
        pass
    raw_tags = item.get('tags') or item.get('topics') or []
    tag_text = ' '.join(str(tag) for tag in raw_tags) if isinstance(raw_tags, list) else str(raw_tags)
    text = ' '.join(str(item.get(key) or '') for key in ('name', 'title', 'description')) + ' ' + tag_text
    text = text.casefold()
    tokens = extract_search_tokens_lz(keyword)
    match = sum(token in text for token in tokens) / len(tokens) if tokens else 0
    return round(40 * popularity + 25 * activity + 35 * match, 2)


def merge_resources_lz(items, limit):
    """按 URL 去重，保留质量分较高的记录。"""
    unique = {}
    for item in items:
        if not isinstance(item, dict) or not item.get('url'):
            continue
        previous = unique.get(item['url'])
        if previous is None or item.get('quality_score', 0) > previous.get('quality_score', 0):
            unique[item['url']] = item
    return sorted(unique.values(), key=lambda row: row.get('quality_score', 0), reverse=True)[:limit]


def cached_resources_lz(keyword, limit, db_path):
    """查询 SQLite 与静态种子缓存，数据库不可用时仍可离线搜索。"""
    items = get_resources_lz(db_path=db_path)
    items.extend(load_seed_resources_lz())
    terms = keyword.casefold().split()
    selected = []
    for item in items:
        if not isinstance(item, dict):
            continue
        text = ' '.join(
            str(item.get(key) or '')
            for key in ('title', 'description', 'subject', 'tags', 'notes')
        ).casefold()
        if all(term in text for term in terms):
            selected.append(item)
    return merge_resources_lz(selected, limit)


def fetch_live_lz(keyword, limit, token, db_path, subject=''):
    """共享 GitHub 检索实现；subject 仅指定实时结果入库归属，留空使用关键词。"""
    limit = normalize_limit_lz(limit)
    if not isinstance(keyword, str) or not keyword.strip():
        return {'ok': False, 'source_mode': 'cache', 'message': '请输入搜索关键词', 'items': []}
    keyword = keyword.strip()
    failure_hint = '联网检索不可用'
    try:
        if requests is None:
            raise RuntimeError('未安装 requests')
        headers = {'User-Agent': 'CS-Study-Planner', 'Accept': 'application/vnd.github+json'}
        configured_token = load_github_token_lz(token)
        if configured_token:
            headers['Authorization'] = 'Bearer ' + configured_token
        response = requests.get(
            'https://api.github.com/search/repositories',
            params={'q': keyword, 'sort': 'stars', 'order': 'desc', 'per_page': limit},
            headers=headers,
            timeout=8,
        )
        if response.status_code in (403, 429):
            failure_hint = 'GitHub 限流或访问受限'
        elif response.status_code == 401:
            failure_hint = 'GitHub 认证失败'
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get('items'), list):
            raise ValueError('响应结构错误')
        target_subject = subject.strip() if isinstance(subject, str) and subject.strip() else keyword
        items = []
        for raw in payload['items']:
            if not isinstance(raw, dict) or not isinstance(raw.get('html_url'), str) or not raw.get('name'):
                continue
            if is_spam_description_lz(raw.get('description', '')):
                continue
            raw_topics = raw.get('topics') or []
            base_tags = [tag for tag in raw_topics if isinstance(tag, str)] if isinstance(raw_topics, list) else []
            title = str(raw.get('full_name') or raw['name'])
            desc = str(raw.get('description') or '').strip()
            difficulty, tags = infer_resource_meta_lz(title, desc, base_tags)
            items.append({
                'title': title,
                'url': raw['html_url'],
                'source': 'github',
                'subject': target_subject,
                'description': desc,
                'stars': max(0, int(raw.get('stargazers_count') or 0)),
                'language': str(raw.get('language') or ''),
                'difficulty': difficulty,
                'tags': tags,
                'quality_score': score_resource_quality_lz(raw, keyword),
                'updated_at': str(raw.get('pushed_at') or raw.get('updated_at') or ''),
            })
        init_db_lz(db_path)
        saved = save_resources_lz(items, db_path)
        # 仅按本次 URL 集合精准回查持久化记录，避免整表扫描。
        cached = get_resources_by_urls_lz([item['url'] for item in items], db_path=db_path)
        items = [cached.get(item['url'], item) for item in items]
        message = '已获取 GitHub 实时资源'
        if saved != len(items):
            message += '（部分缓存写入失败）'
        if payload.get('incomplete_results'):
            message += '（GitHub 返回的搜索结果不完整）'
        return {
            'ok': True,
            'source_mode': 'live',
            'message': message,
            'items': merge_resources_lz(items, limit),
        }
    except Exception:
        # 不返回请求异常原文，避免认证信息出现在前端提示中。
        items = cached_resources_lz(keyword, limit, db_path)
        return {
            'ok': bool(items),
            'source_mode': 'cache',
            'message': failure_hint + ('，已切换本地缓存' if items else '，本地暂无匹配资源'),
            'items': items,
        }


def fetch_github_resources_lz(keyword, limit=12, token='', subject=''):
    """搜索 GitHub；可选 subject 指定学科，旧调用兼容，联网失败使用缓存。"""
    return fetch_live_lz(keyword, limit, token, DEFAULT_DB, subject=subject)


def search_all_resources_lz(keyword, limit=15, prefer_live=True, db_path=DEFAULT_DB, subject=''):
    """双源并发聚合并去重排序；可选 subject 控制实时入库归属，不限制跨学科搜索。"""
    if not isinstance(keyword, str) or not keyword.strip():
        return {'ok': False, 'source_mode': 'cache', 'message': '请输入搜索关键词', 'items': []}
    limit = normalize_limit_lz(limit, 15)
    keyword = keyword.strip()
    local = cached_resources_lz(keyword, limit, db_path)
    result = {'ok': bool(local), 'source_mode': 'cache', 'message': '使用本地资源', 'items': list(local)}
    if prefer_live:
        # 并发前先完成一次建表，避免双线程冷启动同时建表争用锁。
        init_db_lz(db_path)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(fetch_live_lz, keyword, limit, '', db_path, subject),
                executor.submit(fetch_gitee_resources_lz, keyword, min(limit, 8), db_path, subject),
            ]
            messages = []
            for future in futures:
                try:
                    pack = future.result()
                    result['items'].extend(pack['items'])
                    messages.append(pack['message'])
                    if pack['source_mode'] == 'live':
                        result['source_mode'] = 'live'
                        result['ok'] = True
                except Exception:
                    messages.append('部分来源不可用，已保留其他来源结果')
            result['message'] = '；'.join(messages)
    result['items'] = merge_resources_lz(result['items'], limit)
    result['ok'] = bool(result['items']) or result['ok']
    return result


def recommend_resources_lz(node_id, top_k=6, db_path=DEFAULT_DB):
    """按节点学情、语义相似度与未学优先策略在本学科资源中智能推荐。"""
    nodes = get_knowledge_nodes_lz(db_path=db_path)
    node = next((item for item in nodes if item['id'] == node_id), None)
    if node is None:
        return {'strategy': '知识点不存在', 'node_name': '', 'items': []}
    weak = node['status'] == 'weak' or node['last_score'] < 0.6
    advanced = not weak and (node['status'] == 'mastered' or node['last_score'] >= 0.85)
    strategy = '补弱入门推荐' if weak else ('进阶实战推荐' if advanced else '巩固提升推荐')
    tokens = extract_search_tokens_lz(node['name'])
    ranked = []
    for item in get_resources_lz(subject=node['subject'], db_path=db_path):
        tags = {str(tag).casefold() for tag in item['tags']}
        bonus = 0
        if weak:
            bonus = 30 * (item['difficulty'] == 'beginner') + 25 * bool(tags & {'tutorial', 'guide'})
        elif advanced:
            bonus = (
                30 * (item['difficulty'] in ('intermediate', 'advanced'))
                + 25 * bool(tags & {'project', 'practice', 'awesome'})
            )
        text = ' '.join([item['title'], item['description']] + item['tags']).casefold()
        semantic = 20 * sum(token in text for token in tokens) / len(tokens) if tokens else 0
        penalty = 12 if item['status'] == 'done' else 0
        ranked.append((item['quality_score'] + bonus + semantic - penalty, item))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return {
        'strategy': strategy,
        'node_name': node['name'],
        'items': [pair[1] for pair in ranked[:normalize_limit_lz(top_k, 6)]],
    }


def is_spam_description_lz(text):
    """识别全角空格填充和超长重复 SEO 简介，避免垃圾仓参与评分与缓存。"""
    if not isinstance(text, str):
        return False
    if text.count('\u3000') >= 8 or len(text) > 2000:
        return True
    if len(text) > 200 and len(set(text)) / len(text) < 0.05:
        return True
    return False


def fetch_gitee_resources_lz(keyword, limit=8, db_path=DEFAULT_DB, subject=''):
    """免密钥检索 Gitee 并缓存；失败返回空 items，不影响其他资源源。"""
    empty = {'ok': False, 'source_mode': 'cache', 'message': 'Gitee 暂不可用', 'items': []}
    if not isinstance(keyword, str) or not keyword.strip() or requests is None:
        return empty
    try:
        clean_limit = normalize_limit_lz(limit, 8)
        params = {
            'q': keyword.strip(),
            'sort': 'stars_count',
            'order': 'desc',
            'per_page': clean_limit,
        }
        token = load_gitee_token_lz()
        if token:
            params['access_token'] = token
        response = requests.get(
            'https://gitee.com/api/v5/search/repositories',
            params=params,
            headers={'User-Agent': 'CS-Study-Planner'},
            timeout=6,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            return empty
        target_subject = subject.strip() if isinstance(subject, str) and subject.strip() else keyword.strip()
        items = []
        for raw in payload:
            if not isinstance(raw, dict) or not raw.get('name') or not isinstance(raw.get('html_url'), str):
                continue
            if is_spam_description_lz(raw.get('description', '')):
                continue
            try:
                stars = max(0, int(raw.get('stargazers_count', raw.get('stars_count', 0)) or 0))
            except (ValueError, TypeError, OverflowError):
                continue
            normalized = dict(raw, stars=stars)
            difficulty, tags = infer_resource_meta_lz(raw['name'], raw.get('description', ''))
            items.append({
                'title': str(raw.get('full_name') or raw['name']),
                'url': raw['html_url'],
                'source': 'gitee',
                'subject': target_subject,
                'description': str(raw.get('description') or '').strip(),
                'stars': stars,
                'language': str(raw.get('language') or ''),
                'difficulty': difficulty,
                'tags': tags,
                'quality_score': score_resource_quality_lz(normalized, keyword),
                'updated_at': str(raw.get('pushed_at') or raw.get('updated_at') or ''),
            })
        init_db_lz(db_path)
        saved = save_resources_lz(items, db_path)
        cached = get_resources_by_urls_lz([item['url'] for item in items], db_path=db_path)
        items = [cached.get(row['url'], row) for row in items]
        return {
            'ok': True,
            'source_mode': 'live',
            'message': '已获取 Gitee 实时资源' if saved == len(items) else 'Gitee 获取成功，部分缓存失败',
            'items': merge_resources_lz(items, clean_limit),
        }
    except Exception:
        return empty


def infer_resource_meta_lz(title, description, tags=None):
    """依据入门、实战和高级关键词推断难度与标签，并保留输入标签。"""
    result = list(dict.fromkeys(
        tag.strip() for tag in (tags if isinstance(tags, list) else [])
        if isinstance(tag, str) and tag.strip()
    ))
    text = f'{title or ""} {description or ""} {" ".join(result)}'.casefold()
    advanced = any(word in text for word in ('advanced', '源码', '内核', '高级', '进阶'))
    project = any(word in text for word in ('project', 'practice', '实战', '源码', '项目'))
    beginner = any(word in text for word in ('beginner', 'tutorial', 'guide', '入门', '基础', '教程'))
    if project:
        result.extend(tag for tag in ('project', 'practice') if tag not in result)
    if beginner:
        result.extend(tag for tag in ('tutorial', 'guide') if tag not in result)
    difficulty = 'advanced' if advanced else ('intermediate' if project else ('beginner' if beginner else 'intermediate'))
    return difficulty, result
