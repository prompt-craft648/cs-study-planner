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
CREATE INDEX IF NOT EXISTS idx_resources_subject_score ON resources(subject, quality_score DESC);
CREATE INDEX IF NOT EXISTS idx_nodes_subject_status ON knowledge_nodes(subject, status);
CREATE INDEX IF NOT EXISTS idx_tasks_subject_date ON daily_tasks(subject, plan_date, priority);
CREATE INDEX IF NOT EXISTS idx_quiz_node_created ON quiz_records(node_id, created_at DESC);
"""


def connect_lz(db_path=DEFAULT_DB):
    """建立启用外键与忙等待的连接；调用方负责关闭。"""
    path = os.fspath(db_path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys=ON')
    connection.execute('PRAGMA busy_timeout=5000')
    connection.execute('PRAGMA temp_store=MEMORY')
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
            # 显式获取写锁，避免并发线程先读后写升级锁时触发 SQLITE_BUSY 死锁。
            connection.execute('BEGIN IMMEDIATE')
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
                        or row['source'] not in ('github', 'gitee', 'curated', 'local_note')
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
    """按学科、状态及标题、简介或标签关键词筛选，质量分从高到低返回。"""
    connection = None
    try:
        clauses, parameters = [], []
        for column, value in (('subject', subject), ('status', status)):
            if value:
                clauses.append(f'{column}=?')
                parameters.append(value)
        if keyword:
            clauses.append('(title LIKE ? OR description LIKE ? OR tags LIKE ?)')
            parameters.extend([f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'])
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


def get_resources_by_urls_lz(urls, db_path=DEFAULT_DB):
    """按 URL 集合精准批量回查已入库资源，避免实时采集后整表扫描。"""
    connection = None
    try:
        if not isinstance(urls, (list, tuple, set)):
            return {}
        clean = list(dict.fromkeys(url for url in urls if isinstance(url, str) and url.strip()))
        if not clean:
            return {}
        connection = connect_lz(db_path)
        result = {}
        # 分块查询避免超出 SQLite 参数数量上限。
        for start in range(0, len(clean), 200):
            batch = clean[start:start + 200]
            placeholders = ','.join('?' for _ in batch)
            rows = connection.execute(
                f'SELECT * FROM resources WHERE url IN ({placeholders})',
                batch,
            )
            for row in rows:
                decoded = decode_row_lz(row, ('tags',))
                result[decoded['url']] = decoded
        return result
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return {}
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
            connection.execute('BEGIN IMMEDIATE')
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
        query = ('SELECT q.*, n.name AS node_name, n.subject AS subject FROM quiz_records q '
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


def assign_resource_subject_lz(resource_id, target_subject, db_path=DEFAULT_DB):
    """更新资源学科归属，空字符串表示未归类。"""
    if not isinstance(target_subject, str):
        return False
    return mutate_resource_lz('UPDATE resources SET subject=? WHERE id=?',
                              (target_subject.strip(), resource_id), db_path)


def delete_resource_lz(resource_id, db_path=DEFAULT_DB):
    """按 ID 删除资源，记录不存在返回 False。"""
    return mutate_resource_lz('DELETE FROM resources WHERE id=?', (resource_id,), db_path)


def mutate_resource_lz(sql, parameters, db_path):
    """以单事务执行内部资源变更并确保连接关闭。"""
    connection = None
    try:
        connection = connect_lz(db_path)
        with connection:
            return connection.execute(sql, parameters).rowcount > 0
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return False
    finally:
        if connection is not None:
            connection.close()


def delete_subject_lz(subject, db_path=DEFAULT_DB):
    """原子删除学科的测验、任务和节点；保留独立收藏资源。"""
    connection = None
    try:
        if not isinstance(subject, str) or not subject.strip():
            return False
        connection = connect_lz(db_path)
        with connection:
            connection.execute('DELETE FROM quiz_records WHERE node_id IN (SELECT id FROM knowledge_nodes WHERE subject=?)', (subject,))
            connection.execute('DELETE FROM daily_tasks WHERE subject=? OR node_id IN (SELECT id FROM knowledge_nodes WHERE subject=?)', (subject, subject))
            return connection.execute('DELETE FROM knowledge_nodes WHERE subject=?', (subject,)).rowcount > 0
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return False
    finally:
        if connection is not None:
            connection.close()


def has_prereq_cycle_lz(nodes, target_name, new_prereqs, old_name=''):
    """模拟节点新增或改名，使用迭代 DFS 检查环，避免深递归溢出。"""
    if not isinstance(nodes, list) or not isinstance(new_prereqs, list):
        return True
    graph = {}
    for node in nodes:
        if not isinstance(node, dict) or not isinstance(node.get('name'), str):
            return True
        name = target_name if old_name and node['name'] == old_name else node['name']
        deps = node.get('prerequisites', [])
        if not isinstance(deps, list) or not all(isinstance(dep, str) for dep in deps):
            return True
        graph[name] = [target_name if old_name and dep == old_name else dep for dep in deps]
    graph[target_name] = new_prereqs
    state = {}
    for root in graph:
        stack = [(root, False)]
        while stack:
            name, leaving = stack.pop()
            if leaving:
                state[name] = 2
                continue
            if state.get(name) == 1:
                return True
            if state.get(name) == 2:
                continue
            state[name] = 1
            stack.append((name, True))
            stack.extend((dep, False) for dep in graph.get(name, []) if dep in graph)
    return False


def update_knowledge_node_lz(node_id, subject, name, description, prerequisites, estimated_hours, difficulty, db_path=DEFAULT_DB):
    """事务更新节点，检查重名、前置引用和环路，同步改名引用与日程。"""
    connection = None
    try:
        if (not isinstance(subject, str) or not subject.strip() or not isinstance(name, str) or not name.strip()
                or not isinstance(description, str) or not isinstance(prerequisites, list)
                or not all(isinstance(dep, str) for dep in prerequisites)
                or not validate_number_lz(estimated_hours, 0.5, 20)
                or not isinstance(difficulty, int) or not validate_number_lz(difficulty, 1, 5)):
            return False, '节点参数无效'
        subject, name = subject.strip(), name.strip()
        prerequisites = list(dict.fromkeys(dep.strip() for dep in prerequisites if dep.strip()))
        connection = connect_lz(db_path)
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            nodes = [decode_row_lz(row, ('prerequisites',)) for row in connection.execute('SELECT * FROM knowledge_nodes WHERE subject=?', (subject,))]
            target = next((row for row in nodes if row['id'] == node_id), None)
            if target is None:
                return False, '知识点不存在'
            old = target['name']
            if any(row['name'] == name and row['id'] != node_id for row in nodes):
                return False, '知识点重名'
            names = {row['name'] for row in nodes}
            if any(dep not in names or dep in (old, name) for dep in prerequisites):
                return False, '前置引用无效或引用自身'
            if has_prereq_cycle_lz(nodes, name, prerequisites, old):
                return False, '前置依赖成环'
            connection.execute('UPDATE knowledge_nodes SET name=?,description=?,prerequisites=?,estimated_hours=?,difficulty=? WHERE id=?',
                (name, description, json.dumps(prerequisites, ensure_ascii=False), estimated_hours, difficulty, node_id))
            if name != old:
                connection.execute('UPDATE daily_tasks SET node_name=? WHERE node_id=?', (name, node_id))
                for row in nodes:
                    if row['id'] != node_id and old in row['prerequisites']:
                        deps = [name if dep == old else dep for dep in row['prerequisites']]
                        connection.execute('UPDATE knowledge_nodes SET prerequisites=? WHERE id=?', (json.dumps(deps, ensure_ascii=False), row['id']))
        return True, '知识点更新成功'
    except (sqlite3.Error, OSError, ValueError, TypeError):
        return False, '节点更新失败，已回滚'
    finally:
        if connection is not None:
            connection.close()


def delete_knowledge_node_lz(node_id, subject, db_path=DEFAULT_DB):
    """删除节点及关联历史，清理兄弟前置引用并保护学科最后一个节点。"""
    connection = None
    try:
        connection = connect_lz(db_path)
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            nodes = [decode_row_lz(row, ('prerequisites',)) for row in connection.execute('SELECT * FROM knowledge_nodes WHERE subject=?', (subject,))]
            target = next((row for row in nodes if row['id'] == node_id), None)
            if target is None:
                return False, '知识点不存在'
            if len(nodes) <= 1:
                return False, '每个学科至少保留一个知识点'
            connection.execute('DELETE FROM quiz_records WHERE node_id=?', (node_id,))
            connection.execute('DELETE FROM daily_tasks WHERE node_id=?', (node_id,))
            for row in nodes:
                if row['id'] != node_id and target['name'] in row['prerequisites']:
                    deps = [dep for dep in row['prerequisites'] if dep != target['name']]
                    connection.execute('UPDATE knowledge_nodes SET prerequisites=? WHERE id=?', (json.dumps(deps, ensure_ascii=False), row['id']))
            connection.execute('DELETE FROM knowledge_nodes WHERE id=?', (node_id,))
        return True, '知识点删除成功'
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return False, '删除失败，已回滚'
    finally:
        if connection is not None:
            connection.close()


def export_backup_json_lz(db_path=DEFAULT_DB):
    """一致性快照导出四表原始字段，失败返回空字典而非可误用的空备份。"""
    connection = None
    try:
        connection = connect_lz(db_path)
        with connection:
            connection.execute('BEGIN')
            tables = {name: [dict(row) for row in connection.execute(f'SELECT * FROM {name} ORDER BY id')]
                      for name in ('resources', 'knowledge_nodes', 'daily_tasks', 'quiz_records')}
        return {'app': 'CS-Planner', 'schema_version': 1,
                'exported_at': datetime.now().isoformat(timespec='seconds'), 'tables': tables}
    except (sqlite3.Error, OSError, ValueError, TypeError):
        return {}
    finally:
        if connection is not None:
            connection.close()


def import_backup_json_lz(payload, db_path=DEFAULT_DB):
    """校验版本、完整列及 JSON 列表后原子恢复四表；任何插入失败均回滚。"""
    connection = None
    try:
        names = ('resources', 'knowledge_nodes', 'daily_tasks', 'quiz_records')
        if not isinstance(payload, dict) or type(payload.get('schema_version')) is not int or payload['schema_version'] != 1:
            return False, '备份版本无效'
        tables = payload.get('tables')
        if not isinstance(tables, dict) or not all(isinstance(tables.get(name), list) for name in names):
            return False, '备份表结构不完整'
        connection = connect_lz(db_path)
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            # 不调用种子初始化，避免恢复失败时改变原库。
            for statement in SCHEMA.split(';'):
                if statement.strip():
                    connection.execute(statement)
            for name in reversed(names):
                connection.execute(f'DELETE FROM {name}')
            for name in names:
                columns = [row[1] for row in connection.execute(f'PRAGMA table_info({name})')]
                for raw in tables[name]:
                    if not isinstance(raw, dict) or set(raw) != set(columns):
                        raise ValueError('备份列不完整')
                    row = dict(raw)
                    if type(row['id']) is not int or row['id'] <= 0:
                        raise ValueError('ID 无效')
                    for field in ('tags', 'prerequisites', 'wrong_details'):
                        if field in row:
                            decoded = json.loads(row[field]) if isinstance(row[field], str) else row[field]
                            if not isinstance(decoded, list):
                                raise ValueError('JSON 列必须为列表')
                            row[field] = json.dumps(decoded, ensure_ascii=False, allow_nan=False)
                    connection.execute(f"INSERT INTO {name} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", [row[col] for col in columns])
        return True, '备份恢复成功'
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return False, '备份恢复失败，原数据已保留'
    finally:
        if connection is not None:
            connection.close()


def get_db_overview_lz(db_path=DEFAULT_DB):
    """读取数据库体积和四表计数；不存在时不创建文件。"""
    result = {
        'exists': False,
        'size_kb': 0.0,
        'subjects': 0,
        'resources': 0,
        'knowledge_nodes': 0,
        'daily_tasks': 0,
        'quiz_records': 0,
    }
    connection = None
    try:
        if not os.path.isfile(db_path):
            return result
        result['exists'] = True
        result['size_kb'] = round(os.path.getsize(db_path) / 1024, 2)
        connection = connect_lz(db_path)
        with connection:
            connection.execute('BEGIN')
            counts = {
                table: connection.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                for table in ('resources', 'knowledge_nodes', 'daily_tasks', 'quiz_records')
            }
            counts['subjects'] = connection.execute(
                'SELECT COUNT(DISTINCT subject) FROM knowledge_nodes'
            ).fetchone()[0]
        result.update(counts)
    except (sqlite3.Error, OSError, TypeError, ValueError):
        pass
    finally:
        if connection is not None:
            connection.close()
    return result


def get_global_study_stats_lz(today='', db_path=DEFAULT_DB):
    """按单事务一致性快照聚合全部学科；活跃日以测验日和已完成任务计划日统计。"""
    result = {
        'subject_count': 0,
        'total_nodes': 0,
        'total_mastered': 0,
        'total_weak': 0,
        'global_mastery_pct': 0.0,
        'total_done_tasks': 0,
        'total_tasks': 0,
        'total_done_hours': 0.0,
        'total_quizzes': 0,
        'total_wrongs': 0,
        'active_days': 0,
        'streak_days': 0,
        'per_subject': [],
    }
    connection = None
    try:
        current = date.fromisoformat(today) if today else date.today()
        if not os.path.isfile(db_path):
            return result
        connection = connect_lz(db_path)
        with connection:
            connection.execute('BEGIN')
            nodes = [
                decode_row_lz(row, ('prerequisites',))
                for row in connection.execute('SELECT * FROM knowledge_nodes ORDER BY subject, id')
            ]
            tasks = [dict(row) for row in connection.execute('SELECT * FROM daily_tasks')]
            quizzes = [
                decode_row_lz(row, ('wrong_details',))
                for row in connection.execute('SELECT * FROM quiz_records')
            ]
        from .forgetting import compute_node_retention_lz

        due = set()
        for node in nodes:
            evaluated = compute_node_retention_lz(node, current)
            if evaluated is not None and (evaluated[0] < 70 or evaluated[1]):
                due.add(node['id'])

        for subject in sorted({node['subject'] for node in nodes}):
            selected = [n for n in nodes if n['subject'] == subject]
            ids = {n['id'] for n in selected}
            subj_quizzes = [q for q in quizzes if q['node_id'] in ids]
            subj_tasks = [t for t in tasks if t['subject'] == subject]
            done = [t for t in subj_tasks if t['completed']]
            mastered = sum(n['status'] == 'mastered' for n in selected)
            result['per_subject'].append({
                'subject': subject,
                'node_count': len(selected),
                'mastered_count': mastered,
                'weak_count': sum(n['status'] == 'weak' for n in selected),
                'due_count': sum(n['id'] in due for n in selected),
                'mastery_pct': round(mastered / len(selected) * 100, 1),
                'coverage_pct': round(sum(n['status'] != 'pending' for n in selected) / len(selected) * 100, 1),
                'avg_ef': round(sum(n['ef'] for n in selected) / len(selected), 2),
                'avg_quiz_pct': round(sum(q['score_rate'] for q in subj_quizzes) / len(subj_quizzes) * 100, 1)
                if subj_quizzes else 0.0,
                'quiz_count': len(subj_quizzes),
                'wrong_count': sum(len(q['wrong_details']) for q in subj_quizzes),
                'done_tasks': len(done),
                'total_tasks': len(subj_tasks),
                'done_hours': round(sum(t['allocated_hours'] for t in done), 2),
            })

        active = set()
        stamps = [q['created_at'] for q in quizzes] + [t['plan_date'] for t in tasks if t['completed']]
        for stamp in stamps:
            try:
                day = datetime.fromisoformat(stamp).date()
                if day <= current:
                    active.add(day)
            except (ValueError, TypeError):
                continue

        cursor = current if current in active else current - timedelta(days=1)
        streak = 0
        while cursor in active:
            streak += 1
            cursor -= timedelta(days=1)

        total_mastered = sum(n['status'] == 'mastered' for n in nodes)
        result.update({
            'subject_count': len(result['per_subject']),
            'total_nodes': len(nodes),
            'total_mastered': total_mastered,
            'total_weak': sum(n['status'] == 'weak' for n in nodes),
            'global_mastery_pct': round(total_mastered / len(nodes) * 100, 1) if nodes else 0.0,
            'total_done_tasks': sum(bool(t['completed']) for t in tasks),
            'total_tasks': len(tasks),
            'total_done_hours': round(sum(t['allocated_hours'] for t in tasks if t['completed']), 2),
            'total_quizzes': len(quizzes),
            'total_wrongs': sum(len(q['wrong_details']) for q in quizzes),
            'active_days': len(active),
            'streak_days': streak,
        })
        return result
    except (sqlite3.Error, OSError, TypeError, ValueError, OverflowError):
        return result
    finally:
        if connection is not None:
            connection.close()
