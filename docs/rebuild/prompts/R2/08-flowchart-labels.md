# 2.8 Flowchart labels

**Release:** R2 · **Depends on:** 1.9, 2.6 · **Covers:** V-07 · **Estimate:** 4 days

## Goal
Label flowchart boxes that their code cannot label well, with ONE LLM call per function; keep code text
for simple boxes; store every label as a slot anchored to its node's code.

## Context — read first
- `analyzer/flowchart/cfg.py`, `analyzer/flowchart/boxtext.py` (`simple` nodes), `analyzer/flowchart/dot.py`
- `analyzer/llm/prompts/templates/flowchart_labels.md`, `analyzer/slots/*.py`
- `OLD_REPO/engine/flowchart/llm/generator.py` (what labels look like today; it batches 4 nodes per call — do not copy that)

## Files
- create `analyzer/flowchart/labels.py`; edit `analyzer/flowchart/task.py`, the template (bump version)
- create `tests/unit/test_flowchart_labels.py`

## Steps
1. For each function: nodes that are not `simple` and not start/end go into one request with the function's code, its
   description, and its callees' descriptions (up to 4 levels, trimmable). Schema: list of `{id, label}` where `id` is the node id.
2. A function with no such node makes no call.
3. Validate ids as in task 2.7 (set equality, no position matching). A label longer than 80 characters is cut at a word
   boundary and logged.
4. Each label and each code-text box is written as a `flowchart_label` slot (code-text boxes with `llm_text` = the code text)
   anchored to the node's lines; the DOT uses `text_of(slot)`.
5. Task key: CFG hash + function description hash + callee description hashes + prompt hash + model.

## Do not
- change the graph's shape based on the LLM answer.
- split one function's nodes over several calls unless the prompt exceeds the budget (then halve and log).

## Passing criteria
1. `pytest tests/unit/test_flowchart_labels.py -q` passes, with tests for: one call per function; a function of only simple nodes makes no call;
   labels stored against the right node ids when the answer is shuffled; every node has a slot with an anchor inside the function's body.
2. On the sample, label calls / printed functions is at most 1 (report the numbers).
3. The DOT for a function shows a corrected `human_text` when one is set (test).
4. `mypy analyzer` passes.
