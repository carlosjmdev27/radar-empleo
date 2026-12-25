import pytest

from app.core.catalog import CATALOG
from app.core.normalize import normalize_skill, normalize_text


@pytest.mark.parametrize("raw", ["Node", "NodeJS", " node.js ", "Node JS"])
def test_node_variants_map_to_canonical(raw: str) -> None:
    assert normalize_skill(raw) == "node.js"


def test_accents_and_case_removed() -> None:
    assert normalize_skill("Pythón") == "python"
    assert normalize_skill("MICROSERVICIOS") == "microservicios"


def test_unknown_skill_is_cleaned_not_dropped() -> None:
    assert normalize_skill("  Power   BI ") == "power bi"


def test_normalize_text_keeps_newlines() -> None:
    assert normalize_text("Se Valora:\nReact") == "se valora:\nreact"


def test_catalog_aliases_are_normalized() -> None:
    for canonical, aliases in CATALOG.items():
        assert canonical in aliases
        assert all(alias == normalize_text(alias).strip() for alias in aliases)


def test_aliases_are_unique_across_catalog() -> None:
    all_aliases = [alias for aliases in CATALOG.values() for alias in aliases]
    assert len(all_aliases) == len(set(all_aliases))


@pytest.mark.parametrize(("raw", "canonical"), [("React JS", "react"), ("REST API", "rest")])
def test_common_variants_cross_with_catalog(raw: str, canonical: str) -> None:
    assert normalize_skill(raw) == canonical


def test_invisible_characters_removed_before_collapsing_spaces() -> None:
    assert normalize_skill("node \u200b js") == "node.js"
    assert normalize_skill("react\u200b\nnative") == "react native"
