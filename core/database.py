"""SQLite 初始化、幂等演示数据与基础 CRUD；失败返回约定的空结果。"""

import json
import math
import os
import sqlite3
from datetime import date, datetime, timedelta

from .models import KnowledgeNode, Resource


DEFAULT_DB = 'data/study_planner.db'
SEED_FILE = os.path.join(os.path.dirname(__file__), '..', 'data', 'seed_resources.json')
SCHEMA = """
CREATE TABLE IF NOT EXISTS resources (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, url TEXT NOT NULL UNIQUE,
 source TEXT, subject TEXT, description TEXT, stars INTEGER, language TEXT,
 difficulty TEXT, tags TEXT, quality_score REAL, status TEXT, notes TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS knowledge_nodes (
 id INTEGER PRIMARY KEY, subject TEXT NOT NULL, name TEXT NOT NULL,
 description TEXT, prerequisites TEXT, estimated_hours REAL, difficulty INTEGER,
 status TEXT, ef REAL DEFAULT 2.5, interval_days INTEGER DEFAULT 1,
 repetitions INTEGER DEFAULT 0, last_score REAL, last_reviewed_at TEXT,
 next_review_date TEXT, UNIQUE(subject, name)
);
CREATE TABLE IF NOT EXISTS daily_tasks (
 id INTEGER PRIMARY KEY, subject TEXT, node_id INTEGER REFERENCES knowledge_nodes(id),
 node_name TEXT, plan_date TEXT, task_type TEXT, allocated_hours REAL,
 priority INTEGER, completed INTEGER, reason TEXT
);
CREATE TABLE IF NOT EXISTS quiz_records (
 id INTEGER PRIMARY KEY, node_id INTEGER REFERENCES knowledge_nodes(id),
 score_rate REAL, total_questions INTEGER, correct_count INTEGER,
 wrong_details TEXT, created_at TEXT
);
"""


def connect_lz(db_path=DEFAULT_DB):
    """建立启用外键的连接；调用方负责关闭。"""
    path = os.fspath(db_path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    connection = sqlite3.connect(path, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys=ON')
    return connection


def decode_row_lz(row, fields=()) -> dict:
    """还原 JSON 列表字段；损坏的缓存字段按空列表处理。"""
    result = dict(row)
    for name in fields:
        try:
            value = json.loads(result[name] or '[]')
            result[name] = value if isinstance(value, list) else []
        except (ValueError, TypeError):
            result[name] = []
    return result


def validate_number_lz(value, minimum, maximum=None) -> bool:
    """拒绝非数值、布尔值、无穷值和范围外的数值。"""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= minimum
            and (maximum is None or value <= maximum))


def init_db_lz(db_path=DEFAULT_DB):
    """创建四张表；空库自动加载演示数据，重复调用不覆盖用户数据。"""
    connection = None
    try:
        connection = connect_lz(db_path)
        with connection:
            connection.executescript(SCHEMA)
        empty = all(connection.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] == 0
                    for table in ('resources', 'knowledge_nodes', 'daily_tasks', 'quiz_records'))
        if empty:
            return bool(seed_demo_data_lz(db_path))
        return True
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return False
    finally:
        if connection is not None:
            connection.close()


def save_resources_lz(resources, db_path=DEFAULT_DB):
    """按 URL 插入或更新资源；更新缓存时保留未显式传入的收藏状态和笔记。"""
    connection = None
    try:
        if not isinstance(resources, list):
            return 0
        connection = connect_lz(db_path)
        count = 0
        with connection:
            for item in resources:
                if not isinstance(item, dict):
                    continue
                existing = connection.execute('SELECT * FROM resources WHERE url=?',
                                              (item.get('url', ''),)).fetchone()
                row = Resource().to_dict_lz()
                if existing:
                    row.update(decode_row_lz(existing, ('tags',)))
                row.update({key: value for key, value in item.items() if key in row and key != 'id'})
                if (not isinstance(row['url'], str) or not row['url'].strip()
                        or not isinstance(row['title'], str) or not row['title'].strip()
                        or row['source'] not in ('github', 'curated', 'local_note')
                        or row['difficulty'] not in ('beginner', 'intermediate', 'advanced')
                        or row['status'] not in ('todo', 'learning', 'done')
                        or not isinstance(row['tags'], list)
                        or not all(isinstance(tag, str) for tag in row['tags'])
                        or not validate_number_lz(row['stars'], 0) or not isinstance(row['stars'], int)
                        or not validate_number_lz(row['quality_score'], 0, 100)
                        or not all(isinstance(row[key], str) for key in
                                   ('subject', 'description', 'language', 'notes', 'updated_at'))):
                    continue
                row.pop('id')
                row['tags'] = json.dumps(row['tags'], ensure_ascii=False)
                row['updated_at'] = row['updated_at'] or datetime.now().isoformat(timespec='seconds')
                columns = list(row)
                updates = ','.join(f'{key}=excluded.{key}' for key in columns if key != 'url')
                connection.execute(f"INSERT INTO resources ({','.join(columns)}) VALUES "
                                   f"({','.join('?' for _ in columns)}) ON CONFLICT(url) DO UPDATE SET {updates}",
                                   list(row.values()))
                count += 1
        return count
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return 0
    finally:
        if connection is not None:
            connection.close()


def get_resources_lz(subject='', status='', keyword='', db_path=DEFAULT_DB):
    """按学科、状态及标题或简介关键词筛选，质量分从高到低返回。"""
    connection = None
    try:
        clauses, parameters = [], []
        for column, value in (('subject', subject), ('status', status)):
            if value:
                clauses.append(f'{column}=?')
                parameters.append(value)
        if keyword:
            clauses.append('(title LIKE ? OR description LIKE ?)')
            parameters.extend([f'%{keyword}%', f'%{keyword}%'])
        query = 'SELECT * FROM resources'
        if clauses:
            query += ' WHERE ' + ' AND '.join(clauses)
        connection = connect_lz(db_path)
        return [decode_row_lz(row, ('tags',)) for row in connection.execute(
            query + ' ORDER BY quality_score DESC, id ASC', parameters)]
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return []
    finally:
        if connection is not None:
            connection.close()


def update_resource_note_lz(resource_id, status, notes, db_path=DEFAULT_DB):
    """更新收藏状态和笔记；非法参数或记录不存在时返回 False。"""
    connection = None
    try:
        if status not in ('todo', 'learning', 'done') or not isinstance(notes, str):
            return False
        connection = connect_lz(db_path)
        with connection:
            cursor = connection.execute('UPDATE resources SET status=?, notes=? WHERE id=?',
                                        (status, notes, resource_id))
        return cursor.rowcount > 0
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return False
    finally:
        if connection is not None:
            connection.close()


def save_knowledge_nodes_lz(subject, nodes, db_path=DEFAULT_DB):
    """按学科和名称保存节点；同名节点保留原有学情并仅更新显式给出的字段。"""
    connection = None
    try:
        if not isinstance(subject, str) or not subject.strip() or not isinstance(nodes, list):
            return []
        connection = connect_lz(db_path)
        ids = []
        with connection:
            for item in nodes:
                if not isinstance(item, dict) or not isinstance(item.get('name'), str) or not item['name'].strip():
                    continue
                existing = connection.execute('SELECT * FROM knowledge_nodes WHERE subject=? AND name=?',
                                              (subject, item['name'])).fetchone()
                row = KnowledgeNode().to_dict_lz()
                if existing:
                    row.update(decode_row_lz(existing, ('prerequisites',)))
                row.update({key: value for key, value in item.items() if key in row and key != 'id'})
                row['subject'] = subject
                if (not isinstance(row['prerequisites'], list)
                        or not all(isinstance(name, str) for name in row['prerequisites'])
                        or row['status'] not in ('pending', 'learning', 'weak', 'mastered')
                        or not validate_number_lz(row['estimated_hours'], 0) or row['estimated_hours'] == 0
                        or not isinstance(row['difficulty'], int) or not validate_number_lz(row['difficulty'], 1, 5)
                        or not validate_number_lz(row['ef'], 1.3)
                        or not isinstance(row['interval_days'], int) or not validate_number_lz(row['interval_days'], 1)
                        or not isinstance(row['repetitions'], int) or not validate_number_lz(row['repetitions'], 0)
                        or not validate_number_lz(row['last_score'], 0, 1)
                        or not all(isinstance(row[key], str) for key in
                                   ('description', 'last_reviewed_at', 'next_review_date'))):
                    continue
                # 校验有值的日期，避免给后续复习算法留下不可解析数据。
                if row['last_reviewed_at']:
                    datetime.fromisoformat(row['last_reviewed_at'])
                if row['next_review_date']:
                    date.fromisoformat(row['next_review_date'])
                row.pop('id')
                row['prerequisites'] = json.dumps(row['prerequisites'], ensure_ascii=False)
                columns = list(row)
                updates = ','.join(f'{key}=excluded.{key}' for key in columns if key not in ('subject', 'name'))
                connection.execute(f"INSERT INTO knowledge_nodes ({','.join(columns)}) VALUES "
                                   f"({','.join('?' for _ in columns)}) ON CONFLICT(subject,name) DO UPDATE SET {updates}",
                                   list(row.values()))
                ids.append(connection.execute('SELECT id FROM knowledge_nodes WHERE subject=? AND name=?',
                                              (subject, row['name'])).fetchone()[0])
        return ids
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return []
    finally:
        if connection is not None:
            connection.close()


def get_knowledge_nodes_lz(subject='', db_path=DEFAULT_DB):
    """查询知识点并将 prerequisites 还原为列表。"""
    connection = None
    try:
        connection = connect_lz(db_path)
        query = 'SELECT * FROM knowledge_nodes'
        parameters = ()
        if subject:
            query += ' WHERE subject=?'
            parameters = (subject,)
        return [decode_row_lz(row, ('prerequisites',))
                for row in connection.execute(query + ' ORDER BY id', parameters)]
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return []
    finally:
        if connection is not None:
            connection.close()


def save_quiz_record_lz(node_id, score_rate, total_q, correct_q, wrong_details, db_path=DEFAULT_DB):
    """保存合法测验；节点不存在或题数、分数非法时返回 0。"""
    connection = None
    try:
        if (not isinstance(node_id, int) or not validate_number_lz(node_id, 1)
                or not validate_number_lz(score_rate, 0, 1)
                or not isinstance(total_q, int) or not validate_number_lz(total_q, 1)
                or not isinstance(correct_q, int) or not validate_number_lz(correct_q, 0, total_q)
                or not isinstance(wrong_details, list)
                or not all(isinstance(item, dict) for item in wrong_details)):
            return 0
        details = json.dumps(wrong_details, ensure_ascii=False, allow_nan=False)
        connection = connect_lz(db_path)
        with connection:
            cursor = connection.execute('INSERT INTO quiz_records '
                                        '(node_id,score_rate,total_questions,correct_count,wrong_details,created_at) '
                                        'VALUES (?,?,?,?,?,?)', (node_id, score_rate, total_q, correct_q,
                                        details, datetime.now().isoformat(timespec='seconds')))
        return cursor.lastrowid
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return 0
    finally:
        if connection is not None:
            connection.close()


def get_quiz_history_lz(subject='', node_id=None, db_path=DEFAULT_DB):
    """按时间倒序查询测验，附带知识点名和已反序列化的错题。"""
    connection = None
    try:
        clauses, parameters = [], []
        if subject:
            clauses.append('n.subject=?')
            parameters.append(subject)
        if node_id is not None:
            clauses.append('q.node_id=?')
            parameters.append(node_id)
        query = ('SELECT q.*, n.name AS node_name FROM quiz_records q '
                 'JOIN knowledge_nodes n ON n.id=q.node_id')
        if clauses:
            query += ' WHERE ' + ' AND '.join(clauses)
        connection = connect_lz(db_path)
        return [decode_row_lz(row, ('wrong_details',)) for row in connection.execute(
            query + ' ORDER BY q.created_at DESC, q.id DESC', parameters)]
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return []
    finally:
        if connection is not None:
            connection.close()


def seed_demo_data_lz(db_path=DEFAULT_DB):
    """补充三科演示数据；已有节点、资源和历史记录均不会重复或被覆盖。"""
    connection = None
    try:
        with open(SEED_FILE, encoding='utf-8') as stream:
            resources = json.load(stream)
        if not isinstance(resources, list):
            return {}
        connection = connect_lz(db_path)
        with connection:
            connection.executescript(SCHEMA)
        counts = {'resources': 0, 'knowledge_nodes': 0, 'daily_tasks': 0, 'quiz_records': 0}
        existing_urls = {row[0] for row in connection.execute('SELECT url FROM resources')}
        counts['resources'] = save_resources_lz(
            [item for item in resources if item['url'] not in existing_urls], db_path)
        subjects = {
            'Python核心': ['变量与类型', '条件与循环', '函数基础', '组合数据类型', '文件与异常', '类与对象', '模块与包'],
            '数据结构': ['复杂度分析', '数组与链表', '栈与队列', '递归基础', '树与二叉树', '图与遍历', '排序与查找'],
            'MySQL': ['关系数据库基础', '建库与建表', '基础查询', '多表关联', '聚合与子查询', '索引与优化', '事务与隔离'],
        }
        today = date.today()
        for subject, names in subjects.items():
            existing_names = {row[0] for row in connection.execute(
                'SELECT name FROM knowledge_nodes WHERE subject=?', (subject,))}
            nodes = []
            for index, name in enumerate(names):
                if name in existing_names:
                    continue
                nodes.append({'name': name, 'description': f'{subject}：掌握{name}并完成练习',
                              'prerequisites': names[index-1:index] if index else [],
                              'estimated_hours': 1.0 + index * 0.25, 'difficulty': min(5, index + 1),
                              'status': ['mastered', 'weak', 'learning', 'pending'][min(index, 3)],
                              'repetitions': 2 if index == 0 else 0,
                              'interval_days': 6 if index == 0 else 1,
                              'last_score': [0.9, 0.4, 0.7, 0.0][min(index, 3)],
                              'last_reviewed_at': (today - timedelta(days=2)).isoformat() if index < 3 else '',
                              'next_review_date': (today + timedelta(days=4 if index == 0 else -1)).isoformat()
                              if index < 3 else ''})
            counts['knowledge_nodes'] += len(save_knowledge_nodes_lz(subject, nodes, db_path))
            # 仅为明确标为演示数据的节点补历史；不向用户自己建立的学科塞模拟记录。
            with connection:
                for node in connection.execute('SELECT * FROM knowledge_nodes WHERE subject=? ORDER BY id', (subject,)):
                    if node['name'] not in names or node['description'] != f"{subject}：掌握{node['name']}并完成练习":
                        continue
                    index = names.index(node['name'])
                    if index < 3 and not connection.execute('SELECT 1 FROM quiz_records WHERE node_id=?', (node['id'],)).fetchone():
                        correct = [9, 4, 7][index]
                        details = [{'question': f"{node['name']}演示练习", 'answer': '演示错误选项',
                                    'correct_answer': '参考教材解析', 'explanation': '此记录为离线模拟数据'}]
                        connection.execute('INSERT INTO quiz_records (node_id,score_rate,total_questions,correct_count,wrong_details,created_at) '
                                           'VALUES (?,?,?,?,?,?)', (node['id'], correct / 10, 10, correct,
                                           json.dumps(details, ensure_ascii=False), node['last_reviewed_at'] + 'T09:00:00'))
                        counts['quiz_records'] += 1
                    if not connection.execute('SELECT 1 FROM daily_tasks WHERE node_id=?', (node['id'],)).fetchone():
                        connection.execute('INSERT INTO daily_tasks (subject,node_id,node_name,plan_date,task_type,allocated_hours,priority,completed,reason) '
                                           'VALUES (?,?,?,?,?,?,?,?,?)', (subject, node['id'], node['name'],
                                           (today + timedelta(days=max(0, index - 2))).isoformat(),
                                           'remedial' if index == 1 else ('review' if index == 0 else 'learn'),
                                           node['estimated_hours'], 1 if index < 2 else 2,
                                           int(index == 0), '离线演示数据（非实际学习记录）'))
                        counts['daily_tasks'] += 1
        return counts
    except (sqlite3.Error, OSError, TypeError, ValueError, KeyError):
        return {}
    finally:
        if connection is not None:
            connection.close()
