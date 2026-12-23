from app.core.fit import compute_fit
from app.core.types import Requirement


def _req(name: str, kind: str = "required") -> Requirement:
    return Requirement(name, "required" if kind == "required" else "desirable")


def test_design_example_scores_67() -> None:
    reqs = [_req("python"), _req("sql"), _req("node.js"), _req("scrum"), _req("react", "desirable")]
    skills = {"python": 3, "sql": 2, "node.js": 1, "react": 2}
    result = compute_fit(reqs, skills)
    assert result.score == 67
    assert [i.status for i in result.items] == ["met", "met", "partial", "missing", "met"]
    assert [i.name for i in result.items] == ["python", "sql", "node.js", "scrum", "react"]


def test_no_requirements_means_not_calculated() -> None:
    result = compute_fit([], {"python": 3})
    assert result.score is None
    assert result.items == ()


def test_scores_zero_and_hundred() -> None:
    reqs = [_req("python"), _req("git", "desirable")]
    assert compute_fit(reqs, {}).score == 0
    assert compute_fit(reqs, {"python": 2, "git": 3}).score == 100


def test_basic_level_counts_half() -> None:
    reqs = [_req("python"), _req("sql"), *(_req(n, "desirable") for n in "abcdef")]
    assert compute_fit(reqs, {"python": 1}).score == 10


def test_half_percent_rounds_up() -> None:
    reqs = [_req("python"), _req("sql"), _req("git"), _req("docker")]
    # 1 punto de 8 posibles = 12,5 % → 13 (round() de Python daría 12)
    assert compute_fit(reqs, {"python": 1}).score == 13
