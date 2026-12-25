from app.core.extraction import extract_requirements
from app.core.types import Requirement


def test_required_and_desirable_split() -> None:
    text = "Buscamos perfil con Python y SQL.\nSe valora: React y Docker."
    assert extract_requirements(text) == [
        Requirement("docker", "desirable"),
        Requirement("python", "required"),
        Requirement("react", "desirable"),
        Requirement("sql", "required"),
    ]


def test_marker_mid_line_only_affects_what_follows() -> None:
    text = "Python y SQL. Se valora React."
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {"python": "required", "sql": "required", "react": "desirable"}


def test_desirable_block_until_blank_line() -> None:
    text = "Deseable:\n- Scrum\n- Git\n\nImprescindible Node"
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {"scrum": "desirable", "git": "desirable", "node.js": "required"}


def test_required_heading_ends_desirable_block() -> None:
    text = "Se valora Docker\nRequisitos: Python"
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {"docker": "desirable", "python": "required"}


def test_required_wins_over_desirable() -> None:
    text = "Python obligatorio.\nSe valora Python avanzado."
    assert extract_requirements(text) == [Requirement("python", "required")]


def test_javascript_does_not_match_java() -> None:
    names = [r.name for r in extract_requirements("Experiencia en JavaScript")]
    assert names == ["javascript"]


def test_word_boundaries() -> None:
    assert extract_requirements("Equipo reactivo y gitano") == []


def test_accents_and_aliases() -> None:
    names = [r.name for r in extract_requirements("Experiencia con NodeJS y Microservicíos")]
    assert names == ["microservicios", "node.js"]


def test_empty_text_returns_empty_list() -> None:
    assert extract_requirements("") == []


def test_trailing_marker_applies_to_its_line_only() -> None:
    text = "- Python\n- Docker (valorable)\n- SQL\n- Java"
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {
        "python": "required",
        "docker": "desirable",
        "sql": "required",
        "java": "required",
    }


def test_blank_line_right_after_heading_keeps_block_open() -> None:
    text = "Se valora:\n\n- React\n- Docker"
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {"react": "desirable", "docker": "desirable"}


def test_markers_need_whole_words() -> None:
    assert extract_requirements("Detalles indeseables aparte, Python") == [
        Requirement("python", "required")
    ]


def test_feminine_and_plural_required_markers_close_block() -> None:
    text = "Deseable Docker\nExperiencia obligatoria en Python"
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {"docker": "desirable", "python": "required"}


def test_non_technology_marker_bullet_does_not_open_block() -> None:
    text = (
        "Requisitos:\n- 3 años de experiencia con Python\n- Se valora inglés\n"
        "- Docker\n- SQL\n- Git"
    )
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {
        "python": "required",
        "docker": "required",
        "sql": "required",
        "git": "required",
    }


def test_valorable_bullet_does_not_open_block() -> None:
    text = (
        "Qué buscamos:\n- Python\n- Valorable experiencia en startups\n"
        "- Experiencia con Docker y Kubernetes"
    )
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert set(kinds.values()) == {"required"}


def test_sentence_with_marker_does_not_affect_next_line() -> None:
    kinds = {
        r.name: r.kind
        for r in extract_requirements("Es deseable inglés.\nTrabajarás con Python y Docker")
    }
    assert kinds == {"python": "required", "docker": "required"}


def test_js_suffix_of_other_framework_is_not_javascript() -> None:
    assert extract_requirements("Experiencia con Vue.js y Next.js") == []


def test_plain_express_needs_another_technology_on_the_line() -> None:
    assert extract_requirements("Envío express de material de oficina") == []
    kinds = {r.name: r.kind for r in extract_requirements("Backend con Node y Express")}
    assert kinds == {"node.js": "required", "express": "required"}


def test_express_js_is_always_express() -> None:
    assert extract_requirements("Experiencia con Express.js") == [
        Requirement("express", "required")
    ]


def test_required_marker_after_desirable_one_wins_for_what_follows() -> None:
    text = "Se valora Docker, aunque es imprescindible Python"
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {"docker": "desirable", "python": "required"}


def test_new_section_heading_ends_desirable_block() -> None:
    text = "Se valora:\n- Docker\nTu día a día:\n- Programar en Python"
    kinds = {r.name: r.kind for r in extract_requirements(text)}
    assert kinds == {"docker": "desirable", "python": "required"}


def test_repeated_express_alone_is_still_ambiguous() -> None:
    assert extract_requirements("Envío express y recogida express") == []
