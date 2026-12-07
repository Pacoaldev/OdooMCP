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
