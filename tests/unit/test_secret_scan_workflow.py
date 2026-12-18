import re
from pathlib import Path
from types import SimpleNamespace

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "secret-scan.yml"


def concurrency_setting(name: str) -> str:
    block = re.search(r"^concurrency:\n((?:[ \t]+.*\n)+)", WORKFLOW.read_text(), re.MULTILINE)
    assert block, "secret-scan.yml has no top-level concurrency block"
    setting = re.search(rf"^\s+{name}:\s*(.+)$", block.group(1), re.MULTILINE)
    assert setting, f"concurrency has no {name}"
    return setting.group(1).strip()


def evaluate(template: str, **context: object) -> str:
    github = SimpleNamespace(**context)

    def expression(match: re.Match[str]) -> str:
        python = match.group(1).replace("&&", " and ").replace("||", " or ")
        return str(eval(python, {"__builtins__": {}}, {"github": github}))

    return re.sub(r"\$\{\{(.+?)\}\}", expression, template)


def push(run_id: int) -> dict[str, object]:
    return {"event_name": "push", "ref": "refs/heads/main", "run_id": run_id}


def pull_request(run_id: int) -> dict[str, object]:
    return {"event_name": "pull_request", "ref": "refs/pull/38/merge", "run_id": run_id}


def test_every_push_to_main_gets_its_own_concurrency_group():
    group = concurrency_setting("group")
    groups = {evaluate(group, **push(run_id)) for run_id in (101, 102, 103)}
    assert len(groups) == 3


def test_pushes_to_a_pull_request_share_one_group():
    group = concurrency_setting("group")
    assert evaluate(group, **pull_request(201)) == evaluate(group, **pull_request(202))


def test_only_pull_request_runs_cancel_each_other():
    cancel = concurrency_setting("cancel-in-progress")
    assert evaluate(cancel, **pull_request(301)) == "True"
    assert evaluate(cancel, **push(302)) == "False"
