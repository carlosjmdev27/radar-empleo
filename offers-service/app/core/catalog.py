"""Catálogo de tecnologías: nombre canónico → alias (ya normalizados, incluye el canónico).

Sin nombres de una letra ni "go": darían demasiados falsos positivos en textos en español.
"""

CATALOG: dict[str, tuple[str, ...]] = {
    "python": ("python", "python3"),
    "sql": ("sql",),
    "node.js": ("node.js", "node", "nodejs", "node js"),
    "javascript": ("javascript", "js"),
    "typescript": ("typescript", "ts"),
    "react": ("react", "reactjs", "react.js", "react js"),
    "fastapi": ("fastapi",),
    "express": ("express", "express.js", "expressjs"),
    "git": ("git",),
    "github": ("github",),
    "docker": ("docker",),
    "kubernetes": ("kubernetes", "k8s"),
    "scrum": ("scrum",),
    "rest": ("rest", "api rest", "apis rest", "rest api", "rest apis", "restful"),
    "microservicios": ("microservicios", "microservices", "microservicio"),
    "postgresql": ("postgresql", "postgres"),
    "sqlite": ("sqlite",),
    "java": ("java",),
    "linux": ("linux",),
    "ci/cd": ("ci/cd", "cicd"),
}
