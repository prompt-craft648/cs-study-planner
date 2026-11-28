"""与 SQLite 四张表对应的数据模型。"""

from dataclasses import asdict, dataclass, field


@dataclass
class Resource:
    """学习资源及本地收藏状态。"""

    id: int | None = None
    title: str = ''
    url: str = ''
    source: str = 'curated'
    subject: str = ''
    description: str = ''
    stars: int = 0
    language: str = ''
    difficulty: str = 'beginner'
    tags: list[str] = field(default_factory=list)
    quality_score: float = 0.0
    status: str = 'todo'
    notes: str = ''
    updated_at: str = ''

    def to_dict_lz(self) -> dict:
        """返回独立字典，避免修改结果时影响模型。"""
        return asdict(self)


@dataclass
class KnowledgeNode:
    """带前置依赖和间隔复习参数的知识点。"""

    id: int | None = None
    subject: str = ''
    name: str = ''
    description: str = ''
    prerequisites: list[str] = field(default_factory=list)
    estimated_hours: float = 1.0
    difficulty: int = 1
    status: str = 'pending'
    ef: float = 2.5
    interval_days: int = 1
    repetitions: int = 0
    last_score: float = 0.0
    last_reviewed_at: str = ''
    next_review_date: str = ''

    def to_dict_lz(self) -> dict:
        """返回前端可直接消费的知识点字典。"""
        return asdict(self)


@dataclass
class DailyTask:
    """每日学习、复习或补弱任务。"""

    id: int | None = None
    subject: str = ''
    node_id: int | None = None
    node_name: str = ''
    plan_date: str = ''
    task_type: str = 'learn'
    allocated_hours: float = 1.0
    priority: int = 2
    completed: int = 0
    reason: str = ''

    def to_dict_lz(self) -> dict:
        """返回任务字典。"""
        return asdict(self)


@dataclass
class QuizRecord:
    """一次测验的得分与错题详情。"""

    id: int | None = None
    node_id: int | None = None
    score_rate: float = 0.0
    total_questions: int = 0
    correct_count: int = 0
    wrong_details: list[dict] = field(default_factory=list)
    created_at: str = ''

    def to_dict_lz(self) -> dict:
        """返回测验字典。"""
        return asdict(self)
