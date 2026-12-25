# Radar de empleo

App personal para guardar ofertas de empleo, ver qué piden, calcular cuánto encajan con tu perfil y seguir cada candidatura.

> **Estado:** construida y probada (486 tests): dos servicios (Python y Node) que se comunican también cuando uno se cae, una web en React y Docker Compose. La IA está construida y probada, pero apagada (coste 0).

## Qué hace
- Extraer los requisitos de una oferta, con reglas propias o con IA.
- Calcular el encaje con tu perfil y mostrar qué falta.
- Seguir el estado de cada candidatura y crear recordatorios.
- Generar preguntas de entrevista para cada oferta (con IA).

## Arquitectura
| Parte | Tecnología | Responsabilidad |
|---|---|---|
| `offers-service` | Python + FastAPI + SQLite | Ofertas, encaje, candidaturas e IA |
| `reminders-service` | Node + Express + TypeScript + SQLite | Recordatorios |
| `web` | React + Vite + TypeScript + Tailwind | Panel |

Los servicios se comunican por REST con una clave interna y cada uno tiene su propia base de datos. La web habla solo con su mismo origen: Vite (desarrollo) o nginx (Docker) reenvía `/api` y nunca publica `/internal`.

## Puesta en marcha
Con Docker: copia `.env.example` a `.env`, pon una clave aleatoria en `INTERNAL_API_KEY` y ejecuta `docker compose up -d --build`; abre http://127.0.0.1:8080. Sin Docker: cada servicio se arranca por separado (Python con `uvicorn`, Node con `npm start`) y la web con `npm run dev` en http://127.0.0.1:5173.

## Calidad
- Tests: 308 en Python (pytest), 78 en Node y 100 en la web (Vitest + Testing Library).
- Tipado estricto (mypy --strict, TypeScript strict), linters (ruff, ESLint) y auditoría de dependencias (pip-audit, npm audit).
- Seguridad: solo escucha en 127.0.0.1, sin CORS, rutas internas con clave compartida y nunca publicadas, cabeceras de seguridad y ningún secreto en Git ni en las imágenes.

La documentación de trabajo (diseño, bitácora y tablero) es local y no se publica.
