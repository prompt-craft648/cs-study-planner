"""SM-2 测验反馈与可解释的指数记忆衰减模型。"""

import json
import math
import sqlite3
from datetime import date, datetime, timedelta

from .database import DEFAULT_DB, connect_lz, get_knowledge_nodes_lz, validate_number_lz


def parse_today_lz(today=''):
    """解析日期；空值使用系统当天，非法日期由调用方兜底。"""
    return date.fromisoformat(today) if today else date.today()


def calc_sm2_update_lz(ef, interval_days, repetitions, score_rate, today=''):
    """将正确率映射至 0~5，计算新的难度因子、间隔与掌握状态。"""
    try:
        if (not validate_number_lz(ef, 1.3) or not isinstance(interval_days, int) or not validate_number_lz(interval_days, 1)
                or not isinstance(repetitions, int) or not validate_number_lz(repetitions, 0)
                or not validate_number_lz(score_rate, 0, 1)):
            return {}
        current = parse_today_lz(today)
        q = min(5, int(score_rate * 5 + 0.5))
        updated_ef = max(1.3, ef + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
        if score_rate < 0.6:
            repetitions, interval_days, status = 0, 1, 'weak'
        else:
            repetitions += 1
            interval_days = 1 if repetitions == 1 else (6 if repetitions == 2 else max(1, int(interval_days * updated_ef)))
            status = 'mastered' if score_rate >= 0.85 and repetitions >= 2 else 'learning'
        return {'ef': round(updated_ef, 4), 'interval_days': interval_days,
                'repetitions': repetitions, 'last_score': score_rate, 'status': status,
                'last_reviewed_at': current.isoformat(),
                'next_review_date': (current + timedelta(days=interval_days)).isoformat()}
    except (TypeError, ValueError, OverflowError):
        return {}


def apply_quiz_feedback_lz(node_id, score_rate, total_q, correct_q, wrong_details, db_path=DEFAULT_DB):
    """在同一事务保存测验并更新学情，返回前后对比供界面触发重排。"""
    connection = None
    try:
        if (not isinstance(total_q, int) or not validate_number_lz(total_q, 1)
                or not isinstance(correct_q, int) or not validate_number_lz(correct_q, 0, total_q)
                or not isinstance(wrong_details, list)
                or not all(isinstance(item, dict) for item in wrong_details)):
            return {'before': {}, 'after': {}, 'trigger_hint': '测验参数无效'}
        details = json.dumps(wrong_details, ensure_ascii=False, allow_nan=False)
        connection = connect_lz(db_path)
        with connection:
            row = connection.execute('SELECT * FROM knowledge_nodes WHERE id=?', (node_id,)).fetchone()
            if row is None:
                return {'before': {}, 'after': {}, 'trigger_hint': '知识点不存在'}
            before = dict(row)
            before['prerequisites'] = json.loads(before['prerequisites'] or '[]')
            update = calc_sm2_update_lz(before['ef'], before['interval_days'], before['repetitions'], score_rate)
            if not update:
                return {'before': before, 'after': {}, 'trigger_hint': '得分或复习参数无效'}
            connection.execute('INSERT INTO quiz_records (node_id,score_rate,total_questions,correct_count,wrong_details,created_at) '
                               'VALUES (?,?,?,?,?,?)', (node_id, score_rate, total_q, correct_q, details,
                               datetime.now().isoformat(timespec='seconds')))
            connection.execute('UPDATE knowledge_nodes SET ' + ','.join(f'{key}=?' for key in update) + ' WHERE id=?',
                               list(update.values()) + [node_id])
        after = dict(before, **update)
        hint = '卡壳补弱：建议重排并复习前置基础' if update['status'] == 'weak' else (
            '学霸加速：已掌握，可释放后续学习时间' if update['status'] == 'mastered' else '继续巩固：已更新复习日期')
        return {'before': before, 'after': after, 'trigger_hint': hint}
    except (sqlite3.Error, OSError, TypeError, ValueError, OverflowError):
        return {'before': {}, 'after': {}, 'trigger_hint': '反馈保存失败，请检查数据库及参数'}
    finally:
        if connection is not None:
            connection.close()


def calc_retention_curve_lz(ef, interval_days, days_ahead=14):
    """以复习间隔乘难度因子作为稳定度，输出第 0 天起的记忆保留率。"""
    if (not validate_number_lz(ef, 1.3) or not isinstance(interval_days, int) or not validate_number_lz(interval_days, 1)
            or not isinstance(days_ahead, int) or not validate_number_lz(days_ahead, 0, 3650)):
        return []
    stability = ef * interval_days
    return [{'day': day, 'retention': round(100 * math.exp(-day / stability), 2)}
            for day in range(days_ahead + 1)]


def compute_node_retention_lz(node, current):
    """按指定日期计算单节点记忆保留率及是否到期；未学或日期无效返回 None。"""
    if not isinstance(node, dict) or node.get('status') == 'pending' or not node.get('last_reviewed_at'):
        return None
    try:
        reviewed = datetime.fromisoformat(node['last_reviewed_at']).date()
        days = max(0, (current - reviewed).days)
        stability = max(1.3, float(node['ef'])) * max(1, int(node['interval_days']))
        retention = round(100 * math.exp(-days / stability), 2)
        next_date = node.get('next_review_date')
        expired = bool(next_date and date.fromisoformat(next_date) <= current)
        return retention, expired
    except (ValueError, TypeError, OverflowError, KeyError):
        return None


def get_due_review_nodes_lz(subject='', today='', db_path=DEFAULT_DB):
    """筛出已学且保留率低于 70% 或已到复习日的节点，最紧急者优先。"""
    try:
        current = parse_today_lz(today)
        due = []
        for node in get_knowledge_nodes_lz(subject, db_path):
            evaluated = compute_node_retention_lz(node, current)
            if evaluated is None:
                continue
            retention, expired = evaluated
            if retention < 70 or expired:
                due.append(dict(node, current_retention=retention))
        return sorted(due, key=lambda item: (item['current_retention'], item['next_review_date']))
    except (ValueError, TypeError):
        return []


def get_review_forecast_lz(subject='', days=7, today='', db_path=DEFAULT_DB):
    """单次查库预测未来连续日期的复习积压量（假设期间未复习，避免 N+1 查询）。"""
    try:
        if type(days) is not int or not 1 <= days <= 30:
            return []
        start = parse_today_lz(today)
        nodes = get_knowledge_nodes_lz(subject, db_path)
        result = []
        for offset in range(days):
            target_day = start + timedelta(days=offset)
            due = []
            for node in nodes:
                evaluated = compute_node_retention_lz(node, target_day)
                if evaluated is None:
                    continue
                retention, expired = evaluated
                if retention < 70 or expired:
                    due.append((retention, node.get('next_review_date', ''), node['name']))
            due.sort(key=lambda pair: (pair[0], pair[1]))
            result.append({
                'date': target_day.isoformat(),
                'due_count': len(due),
                'nodes': [pair[2] for pair in due],
            })
        return result
    except (ValueError, TypeError, OverflowError):
        return []
