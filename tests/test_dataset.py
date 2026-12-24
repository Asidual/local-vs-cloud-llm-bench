from bench.dataset import (
    PERF_SYSTEM_PROMPT,
    QA_SYSTEM_PROMPT,
    Item,
    new_request_uid,
    perf_messages,
    qa_messages,
    render_user_prompt,
    sample_ids,
)


def _item(i: int, sentence: str = "A short sentence.") -> Item:
    return Item(
        id=f"id{i}",
        question=f"Question number {i}?",
        answer=f"answer{i}",
        titles=[f"Title {i} A", f"Title {i} B"],
        paragraphs=[[f"{sentence} ", f"Second {i}."], [f"Other paragraph {i}."]],
    )


def _items(n: int = 6) -> dict[str, Item]:
    return {it.id: it for it in (_item(i) for i in range(n))}


def test_render_prompt_contains_titles_and_question():
    item = _item(1)
    prompt = render_user_prompt(item)
    assert prompt == (
        "## Title 1 A\nA short sentence. Second 1.\n\n"
        "## Title 1 B\nOther paragraph 1.\n\n"
        "Question: Question number 1?"
    )


def test_system_prompts_exact():
    assert QA_SYSTEM_PROMPT.startswith("Answer the question using only the paragraphs provided.")
    assert qa_messages(_item(0))[0] == {"role": "system", "content": QA_SYSTEM_PROMPT}
    assert perf_messages(_item(0), "abc")[0] == {"role": "system", "content": PERF_SYSTEM_PROMPT}


def test_perf_messages_prefix_request_id():
    item = _item(0)
    msgs = perf_messages(item, "deadbeef")
    assert msgs[1]["role"] == "user"
    assert msgs[1]["content"] == "Request id: deadbeef\n\n" + render_user_prompt(item)


def test_sample_ids_disjoint_deterministic_and_filtered():
    items = _items(6)
    items["long"] = _item(99, sentence="x" * 500)
    a = sample_ids(items, n_quality=3, n_perf=2, max_chars=300)
    b = sample_ids(items, n_quality=3, n_perf=2, max_chars=300)
    assert a == b
    quality, perf = a
    assert len(quality) == 3 and len(perf) == 2
    assert set(quality).isdisjoint(perf)
    assert "long" not in quality and "long" not in perf


def test_perf_prompts_unique_across_sweep():
    pool = [_item(0), _item(1)]
    n_requests = 3 * (54 + 58 + 160)
    contents = []
    for k in range(n_requests):
        item = pool[k % len(pool)]
        contents.append(perf_messages(item, new_request_uid())[1]["content"])
    assert len(set(contents)) == n_requests
