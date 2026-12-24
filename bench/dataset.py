"""HotpotQA (distractor, validation): pinned fetch, deterministic sampling and prompt rendering.

Every backend receives exactly the messages built here, so quality and performance
numbers are comparable across placements.
"""

from __future__ import annotations

import hashlib
import random
import uuid
from dataclasses import dataclass
from pathlib import Path

REPO_ID = "hotpotqa/hotpot_qa"
REVISION = "1908d6afbbead072334abe2965f91bd2709910ab"
FILENAME = "distractor/validation-00000-of-00001.parquet"
SOURCE_URL = f"https://huggingface.co/datasets/{REPO_ID}/resolve/{REVISION}/{FILENAME}"

QA_SYSTEM_PROMPT = (
    "Answer the question using only the paragraphs provided. "
    "Reply with a short phrase copied from the text, or with yes or no for yes/no questions. "
    "Do not explain."
)
PERF_SYSTEM_PROMPT = (
    "Answer the question using only the paragraphs provided. "
    "Explain your reasoning in detail, quoting the relevant sentences."
)


@dataclass(frozen=True)
class Item:
    id: str
    question: str
    answer: str
    titles: list[str]
    paragraphs: list[list[str]]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_dataset(data_dir: Path = Path("data")) -> Path:
    """Download the pinned parquet file into data_dir; print its size and sha256."""
    from huggingface_hub import hf_hub_download

    path = Path(
        hf_hub_download(
            repo_id=REPO_ID,
            repo_type="dataset",
            filename=FILENAME,
            revision=REVISION,
            local_dir=data_dir,
        )
    )
    print(f"{path}  {path.stat().st_size} bytes  sha256={sha256_of(path)}")
    return path


def load_items(parquet: Path) -> dict[str, Item]:
    import pyarrow.parquet as pq

    items: dict[str, Item] = {}
    for row in pq.read_table(parquet).to_pylist():
        context = row["context"]
        items[row["id"]] = Item(
            id=row["id"],
            question=row["question"],
            answer=row["answer"],
            titles=list(context["title"]),
            paragraphs=[list(sentences) for sentences in context["sentences"]],
        )
    return items


def render_user_prompt(item: Item) -> str:
    paragraphs = "\n\n".join(
        f"## {title}\n{''.join(sentences)}" for title, sentences in zip(item.titles, item.paragraphs)
    )
    return f"{paragraphs}\n\nQuestion: {item.question}"


def sample_ids(
    items: dict[str, Item],
    n_quality: int = 500,
    n_perf: int = 400,
    seed: int = 20261202,
    max_chars: int = 7000,
) -> tuple[list[str], list[str]]:
    """Fixed, disjoint (quality, perf) ID lists among items whose prompt fits max_chars."""
    eligible = sorted(i for i, item in items.items() if len(render_user_prompt(item)) <= max_chars)
    if len(eligible) < n_quality + n_perf:
        raise ValueError(f"only {len(eligible)} eligible items, need {n_quality + n_perf}")
    random.Random(seed).shuffle(eligible)
    return eligible[:n_quality], eligible[n_quality : n_quality + n_perf]


def qa_messages(item: Item) -> list[dict]:
    return [
        {"role": "system", "content": QA_SYSTEM_PROMPT},
        {"role": "user", "content": render_user_prompt(item)},
    ]


def perf_messages(item: Item, request_uid: str) -> list[dict]:
    """Performance prompt; the unique request id defeats prompt caching across requests."""
    return [
        {"role": "system", "content": PERF_SYSTEM_PROMPT},
        {"role": "user", "content": f"Request id: {request_uid}\n\n{render_user_prompt(item)}"},
    ]


def new_request_uid() -> str:
    return uuid.uuid4().hex
