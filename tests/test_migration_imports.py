"""Guarded-import suppression for the migration AST scanner.

A compat fallback - ``try: from x import OLD / except ImportError: from y import NEW``
- is the correct porting pattern, so import-shaped rules must not fire inside an
``except ImportError`` handler. Rules that are not import-shaped keep firing
even inside a try block.
"""

import tempfile
from pathlib import Path

from mcp_server_odoo.migration.rules import get_rule
from mcp_server_odoo.migration.scanner import scan_python


def _scan(source: str):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "weak.py"
        path.write_text(source, encoding="utf-8")
        findings, _errors = scan_python(path, "demo", "20.0")
        return {f.rule_id for f in findings}, findings


CORS_RULE = get_rule("ODOO20019")
ACCESS_RIGHTS_RULE = get_rule("ODOO20007")


def test_guarded_import_importerror_not_reported():
    source = (
        "try:\n"
        "    from odoo.http import CORS_MAX_AGE, Dispatcher\n"
        "except ImportError:\n"
        "    from odoo.http.dispatcher import CORS_MAX_AGE, Dispatcher\n"
    )
    rules, _ = _scan(source)
    assert CORS_RULE.id not in rules


def test_unguarded_import_still_reported():
    source = "from odoo.http import CORS_MAX_AGE, Dispatcher\n"
    _rules, findings = _scan(source)
    hits = [f for f in findings if f.rule_id == CORS_RULE.id]
    assert len(hits) == 1


def test_call_rule_inside_try_still_reported():
    source = "try:\n    rec.check_access_rights('read')\nexcept Exception:\n    pass\n"
    rules, _ = _scan(source)
    assert ACCESS_RIGHTS_RULE.id in rules


def test_bare_except_keeps_reporting():
    source = "try:\n    from odoo.http import CORS_MAX_AGE\nexcept Exception:\n    pass\n"
    rules, _ = _scan(source)
    assert CORS_RULE.id in rules
