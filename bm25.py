import math
import re
from collections import Counter
from dataclasses import dataclass


ENGLISH_TOKEN = re.compile(r"[a-zA-Z0-9_]+")
CHINESE_RUN = re.compile(r"[\u4e00-\u9fff]+")

SEARCHABLE_FIELDS = [
    ("实验问题", "question"),
    ("结果证据", "evidence"),
    ("喜欢的部分", "liked"),
    ("怀疑与不足", "disliked"),
    ("生产力与现实价值", "productivity"),
    ("参考文献", "reference_notes"),
    ("下一步决定", "next_action"),
]


def tokenize(text: str) -> list[str]:
    lowered = text.lower()
    tokens = ENGLISH_TOKEN.findall(lowered)

    for run in CHINESE_RUN.findall(lowered):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[index : index + 2] for index in range(len(run) - 1))

    return tokens


@dataclass
class Chunk:
    record_id: int
    title: str
    category: str
    section: str
    text: str
    term_frequency: Counter[str]
    length: int


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.document_count = len(chunks)
        self.average_length = (
            sum(chunk.length for chunk in chunks) / len(chunks) if chunks else 0.0
        )
        self.document_frequency: Counter[str] = Counter()

        for chunk in chunks:
            self.document_frequency.update(chunk.term_frequency.keys())

    def score(self, query_tokens: list[str], chunk: Chunk) -> float:
        score = 0.0

        for term in query_tokens:
            frequency = chunk.term_frequency.get(term, 0)
            if frequency == 0:
                continue

            document_frequency = self.document_frequency.get(term, 0)
            inverse_document_frequency = math.log(
                1
                + (self.document_count - document_frequency + 0.5)
                / (document_frequency + 0.5)
            )
            length_normalization = (
                1
                - self.b
                + self.b * chunk.length / self.average_length
                if self.average_length
                else 1.0
            )
            term_score = (
                frequency
                * (self.k1 + 1)
                / (frequency + self.k1 * length_normalization)
            )
            score += inverse_document_frequency * term_score

        return score

    def search(self, query: str, top_k: int = 8) -> list[tuple[float, Chunk]]:
        query_tokens = tokenize(query)
        ranked = []

        for chunk in self.chunks:
            score = self.score(query_tokens, chunk)
            if score > 0:
                ranked.append((score, chunk))

        ranked.sort(key=lambda item: item[0], reverse=True)
        return ranked[:top_k]


def build_index(experiments, papers_by_experiment=None) -> BM25Index:
    papers_by_experiment = papers_by_experiment or {}
    chunks: list[Chunk] = []

    for experiment in experiments:
        for section, field in SEARCHABLE_FIELDS:
            text = (experiment[field] or "").strip()
            if not text:
                continue

            indexed_text = " ".join(
                [
                    experiment["name"],
                    experiment["category"],
                    section,
                    text,
                ]
            )
            tokens = tokenize(indexed_text)
            chunks.append(
                Chunk(
                    record_id=experiment["id"],
                    title=experiment["name"],
                    category=experiment["category"],
                    section=section,
                    text=text,
                    term_frequency=Counter(tokens),
                    length=len(tokens),
                )
            )

        for paper in papers_by_experiment.get(experiment["id"], []):
            indexed_text = " ".join(
                [
                    experiment["name"],
                    experiment["category"],
                    "关联论文",
                    paper["title"],
                    paper["url"],
                ]
            )
            tokens = tokenize(indexed_text)
            chunks.append(
                Chunk(
                    record_id=experiment["id"],
                    title=experiment["name"],
                    category=experiment["category"],
                    section="关联论文",
                    text=f"{paper['title']}\n{paper['url']}",
                    term_frequency=Counter(tokens),
                    length=len(tokens),
                )
            )

    return BM25Index(chunks)


def clean_preview(text: str, max_chars: int = 520) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= max_chars:
        return compact
    return f"{compact[:max_chars].rstrip()}..."
