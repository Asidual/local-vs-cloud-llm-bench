"""The fixed prompt set used for latency and throughput.

Three prompt sizes, so prefill cost shows up in TTFT:

- short (~20-40 prompt tokens): a question and nothing else;
- medium (~250-350 tokens): a passage and a task on it;
- long (~1,200 tokens): all passages together and a question that needs several of them.

The set is defined in code and never changes silently: its sha256 is written into every
run file (``prompt_set_sha256``), so two runs on different sets are never compared by
mistake. Request ``i`` of a level uses prompt ``i mod len(set)``.
"""

from __future__ import annotations

import hashlib
import json

SYSTEM = "You are a concise, accurate assistant."

SHORT = [
    "Explain in three sentences why the sky looks blue.",
    "What is the difference between a process and a thread?",
    "Give five tips for writing a clear commit message.",
    "Describe how a hash table handles collisions.",
    "What does the CAP theorem say? Answer briefly.",
    "Write a haiku about a rainy morning in a small town.",
    "Why do aeroplanes fly at around 10,000 metres?",
    "List the main steps of making fresh pasta at home.",
    "What is gradient descent, explained to a high-school student?",
    "Compare TCP and UDP in a short table.",
]

PASSAGES = {
    "harbour": (
        "The old harbour of the town was built in the seventeenth century to shelter the "
        "fishing fleet from winter storms. Its two stone breakwaters enclose a basin of about "
        "four hectares, deep enough for small cargo ships at high tide. During the nineteenth "
        "century the harbour handled olive oil, wine and tobacco, and a narrow railway line "
        "connected the quay to the warehouses on the hill. After the Second World War the "
        "trade moved to a larger port twenty kilometres north, and the basin slowly silted "
        "up. In the 1990s the town dredged it again, rebuilt the eastern breakwater and turned "
        "the warehouses into a market, a library and a sailing school. Today the harbour hosts "
        "about two hundred leisure boats in summer and a dozen working fishing boats all year. "
        "The fishermen sell their catch every morning at a covered stall near the lighthouse, "
        "and the market is busiest on Saturdays, when farmers from the inland villages join "
        "them with cheese, vegetables and bread."
    ),
    "battery": (
        "A lithium-ion cell stores energy by moving lithium ions between two electrodes. "
        "During charging, ions leave the cathode, usually a metal oxide, cross the electrolyte "
        "and settle between the graphite layers of the anode. During discharge they travel "
        "back, while electrons flow through the external circuit and power the device. The "
        "cell's capacity fades over time for several reasons: a thin layer called the solid "
        "electrolyte interphase grows on the anode and traps lithium; the cathode material "
        "cracks under repeated expansion and contraction; and at high temperature the "
        "electrolyte slowly decomposes. Fast charging adds a further risk, lithium plating, in "
        "which metallic lithium deposits on the anode surface instead of entering it. Battery "
        "management systems limit these effects by keeping the cell between about twenty and "
        "eighty per cent charge when possible, reducing the charging current when the cell is "
        "cold or nearly full, and balancing the voltage of cells connected in series."
    ),
    "library": (
        "The municipal library opened a pilot project last year that lends tools instead of "
        "books. Residents with a library card can borrow drills, ladders, sewing machines, "
        "camping stoves and about three hundred other items for up to one week. The project "
        "started with donations from a closing hardware shop and a small grant from the "
        "regional government. Volunteers check every returned item, charge the batteries and "
        "record any damage in a shared spreadsheet. In the first twelve months the library "
        "registered 4,100 loans from 1,250 different people; drills and pressure washers were "
        "the most requested items, and only eleven tools were lost or broken beyond repair. "
        "A survey of borrowers found that most of them would otherwise have bought the tool "
        "and used it once or twice. The library now plans to add a repair café on the first "
        "Sunday of each month, where volunteers help residents fix small appliances, bicycles "
        "and clothes, and to publish the list of available tools on its website."
    ),
    "release": (
        "Release 4.2 of the scheduling service changes how recurring jobs are stored. Until "
        "now each recurrence was expanded into individual rows a month ahead, which made the "
        "jobs table grow by about two million rows a week and slowed down the nightly cleanup. "
        "From 4.2 the service stores only the recurrence rule and computes the next run when "
        "the previous one finishes. The migration converts existing rows in batches of ten "
        "thousand and can be paused and resumed; on the staging database it took forty "
        "minutes. Two behaviours change: jobs skipped during a maintenance window are no "
        "longer run afterwards unless the new catch_up flag is set, and the API no longer "
        "returns future occurrences beyond the next one. Clients that relied on the list of "
        "future runs should call the new preview endpoint, which computes up to one hundred "
        "occurrences on request. Rollback is supported until the cleanup step deletes the old "
        "rows, which happens seven days after the migration finishes."
    ),
}

MEDIUM_TASKS = {
    "harbour": "Summarise the history of the harbour in four bullet points.",
    "battery": "Explain to a non-expert why phone batteries lose capacity, using the passage.",
    "library": "Write a short news article, about 150 words, based on the passage.",
    "release": "List every change in release 4.2 that could break an existing client.",
}

LONG_QUESTIONS = [
    "Using all the notes above, which two projects involve volunteers, and what do they do in each?",
    "Using all the notes above, write one paragraph per note on what changed over time.",
]


def _user(content: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]


def default_prompts() -> list[dict]:
    prompts: list[dict] = []
    for i, q in enumerate(SHORT):
        prompts.append({"id": f"short-{i:02d}", "size": "short", "messages": _user(q)})
    for key, passage in PASSAGES.items():
        content = f"{passage}\n\n{MEDIUM_TASKS[key]}"
        prompts.append({"id": f"medium-{key}", "size": "medium", "messages": _user(content)})
    notes = "\n\n".join(f"Note {i + 1}:\n{p}" for i, p in enumerate(PASSAGES.values()))
    for i, q in enumerate(LONG_QUESTIONS):
        prompts.append({"id": f"long-{i:02d}", "size": "long", "messages": _user(f"{notes}\n\n{q}")})
    # Round-robin over the sizes, so even a level of a few requests mixes short and long:
    # short, medium, long, short, medium, long, short, medium, short, medium, short, ...
    by_size = {s: [p for p in prompts if p["size"] == s] for s in ("short", "medium", "long")}
    ordered: list[dict] = []
    while any(by_size.values()):
        for group in by_size.values():
            if group:
                ordered.append(group.pop(0))
    return ordered


def prompt_set_sha256(prompts: list[dict]) -> str:
    blob = json.dumps(prompts, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()
