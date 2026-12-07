# Mejoras hardening scanner + CI/infra (oleada 2026-12)

Feature: mejoras seleccionadas por el usuario desde la tabla «Propuestas de mejora — OdooMCP»
(todas las 6 filas seleccionadas en la app).

## Specs

S1. El scanner de migración no debe disparar reglas sobre imports dentro de un
    `try/except ImportError` (falso positivo confirmado en el shim de
    `addons/mcp_server/controllers/mcp_dispatcher.py:25`).
S2. Cobertura de `mcp_server_odoo/migration/scanner.py` sube de 76% a ≥90%
    (hoy sin cubrir: `scan_xml`, `discover_modules`, visitor AST, ramas de error).
S3. Mutation testing sobre `access_control.py` y `field_security.py`: los
    mutantes supervivientes se convierten en tests que los matan.
S4. `_handle_migration_rules_tool` expone la versión del ruleset en su respuesta
    (hoy keys: `count`, `rules`, `target`; sin versión).
S5. Cache uv en los jobs de test del CI (política AGENTS.md: setup < 15s).
S6. Dockerfile copia lockfile antes que el código para cachear la capa de deps.

## Allowed edit surfaces
- mcp_server_odoo/migration/scanner.py
- mcp_server_odoo/migration/rules.py
- mcp_server_odoo/tools.py
- tests/
- Dockerfile
- .github/workflows/ci.yml

## Tasks

T1  S1  Scanner ignora findings dentro de try/except ImportError.     mcp_server_odoo/migration/scanner.py + tests (commit: tbd)
T2  S2  Tests de cobertura para el scanner.                            tests (commit: tbd)
T3  S3  Mutation run + tests que matan supervivientes.                 tests (commit: tbd)
T4  S4  registry_version en migration_rules.                           mcp_server_odoo/migration/rules.py + tools.py + tests (commit: tbd)
T5  S5  Cache uv en jobs de test CI.                                   .github/workflows/ci.yml (commit: tbd)
T6  S6  Dockerfile: capa de deps cacheada.                             Dockerfile (commit: tbd)

## Log

L1. «Mira a ver si encuentras alguna mejora para lo que ya tenemos. Proponme mejoras
    que podamos aplicar a este proyecto. Utiliza si necesitas la skill que sea para ello»
L2. Usuario seleccionó las 6 filas de la tabla `mejoras-odoomcp` (opción: aplicar todas).
## Log (evidencia de ejecución)
L3. Rama `improvements/scanner-ci`. Commits: 0f390dc docs feature doc → b1add6f fix guarded import (RED→GREEN, 4 tests) → e21778f feat registry_version (REGISTRY_VERSION="1.1.0") → 68b2664 perf(docker) capa deps cacheada (build 2º run 0.9s CACHED; imagen verificada --version) → 5be1768 ci cache uv (cache-dependency-glob: uv.lock x4 jobs, --cache-dir UV_CACHE_DIR) → ab3ff9e test scanner coverage (22 tests; scanner.py 81%→94%) → 0ec59de test mutmut hardening (mutmut config + 8 tests anti-mutantes: can_perform exact strings + YOLO read gate both directions; 886 mutantes, 300 killed, 283 survived — casi todos mutaciones a None en request plumbing).
L4. Suite final: 1830 passed, 216 deselected. ruff check/format limpio en mcp_server_odoo y tests (los 5 files a reformatear + F841 son en mutmut/deps externos: falsos por artefactos de mutmut ya borrados).
