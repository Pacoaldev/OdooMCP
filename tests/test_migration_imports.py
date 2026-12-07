"""Guarded-import suppression for the migration AST scanner.

A compat fallback - ``try: from x import OLD / except ImportError: from y import NEW``
- is the correct porting pattern, so import-shaped rules must not fire inside an
``except ImportError`` handler. Rules that are not import-shaped keep firing
even inside a try block.
"""

import tempfile
from pathlib import Path

from mcp_server_odoo.migration import scanner as scanner_mod
from mcp_server_odoo.migration.rules import get_rule
from mcp_server_odoo.migration.scanner import (
    discover_modules,
    is_module_dir,
    scan_addons,
    scan_module,
    scan_python,
)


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


# --------------------------------------------------------------------------
# T2 coverage: manifest, security CSV, XML, discovery and scan_addons paths.
# --------------------------------------------------------------------------


MANIFEST_GOOD = (
    "{'name': 'Demo', 'version': '20.0.1.0.0', 'depends': ['base'], 'installable': True}"
)
MANIFEST_OLD = "{'name': 'Demo', 'version': '19.0.1.0.0', 'depends': ['base'], 'installable': True}"


def _write_mod(tmp_path, name="demo", manifest=MANIFEST_GOOD, extra=None, security=None, xml=None):
    root = tmp_path / "root"
    mod = root / name
    mod.mkdir(parents=True)
    (mod / "__manifest__.py").write_text(manifest, encoding="utf-8")
    if security:
        sec = mod / "security"
        sec.mkdir(exist_ok=True)
        (sec / "ir.access.csv").write_text(security, encoding="utf-8")
    if xml:
        views = mod / "views"
        views.mkdir(exist_ok=True)
        (views / "demo.xml").write_text(xml, encoding="utf-8")
    if extra:
        for fname, content in extra.items():
            target = mod / fname
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
    return root, mod


def _findings(scan_result, rid):
    out = []
    for m in scan_result.modules:
        out.extend(f for f in m.findings if f.rule_id == rid)
    return out


class TestManifest:
    def test_manifest_bad_literal_reported_as_error(self, tmp_path):
        root, mod = _write_mod(tmp_path, manifest="{'name': 'Demo', broken")
        res = scan_addons([root])
        assert res.modules and res.modules[0].errors
        assert "not a Python dict literal" in res.modules[0].errors[0]["error"]

    def test_manifest_old_version_rule_fires(self, tmp_path):
        root, _mod = _write_mod(tmp_path, manifest=MANIFEST_OLD)
        res = scan_addons([root])
        assert any(f.rule_id == "ODOO20001" for f in res.modules[0].findings)


class TestSecurityCsv:
    LEGACY = (
        "id,name,model_id,group_id/id,perm_read,perm_write,perm_create,perm_unlink\n"
        "a,demo.model,model_demo,,1,1,1,0\n"
    )
    BAD_OP = "id,name,model_id,group_id/id,operation\na,demo.model,model_demo,,xyz\n"
    MISSING = "id,name\na,demo.model\n"
    EMPTY = ""

    def test_legacy_columns(self, tmp_path):
        _root, mod = _write_mod(tmp_path, security=self.LEGACY)
        res = scan_module(mod, "20.0")
        assert any(f.rule_id == "ODOO20018" for f in res.findings)

    def test_bad_operation_with_line_number(self, tmp_path):
        _root, mod = _write_mod(tmp_path, security=self.BAD_OP)
        res = scan_module(mod, "20.0")
        hits = [f for f in res.findings if f.rule_id == "ODOO20017"]
        assert hits and hits[0].line == 2

    def test_missing_column(self, tmp_path):
        _root, mod = _write_mod(tmp_path, security=self.MISSING)
        res = scan_module(mod, "20.0")
        assert any(f.rule_id == "ODOO20016" for f in res.findings)

    def test_empty_csv_error(self, tmp_path):
        # An empty file IS a file to scan, named right: the CSV reader sees
        # no header and the scanner reports an error for the module.
        root, mod = _write_mod(tmp_path)
        sec = mod / "security"
        sec.mkdir()
        (sec / "ir.access.csv").write_text("", encoding="utf-8")
        res = scan_module(mod, "20.0")
        assert res.errors, "expected an error for the empty CSV"
        assert any("empty CSV" in e["error"] for e in res.errors)

    def test_legacy_ir_model_access_file_name(self, tmp_path):
        root, mod = _write_mod(tmp_path)
        sec = mod / "security"
        sec.mkdir()
        (sec / "ir.model.access.csv").write_text("id,name\nx,y\n", encoding="utf-8")
        res = scan_module(mod, "20.0")
        assert any(f.rule_id == "ODOO20002" for f in res.findings)


class TestXml:
    def test_ir_rule_reference_reported(self, tmp_path):
        xml = (
            "<odoo>\n"
            '  <record model="ir.rule" id="some_rule">\n'
            '    <field name="domain_foo">[]</field>\n'
            "  </record>\n"
            "</odoo>\n"
        )
        root, _mod = _write_mod(tmp_path, xml=xml)
        res = scan_addons([root])
        assert _findings(res, "ODOO20015")
        f = _findings(res, "ODOO20015")[0]
        assert f.line == 2

    def test_xml_text_rules_attribution(self, tmp_path):
        xml = '<odoo>\n  <template id="x">fa fa-truck</template>\n</odoo>\n'
        root, _mod = _write_mod(tmp_path, xml=xml)
        res = scan_addons([root])
        hits = _findings(res, "ODOO20014")
        assert hits  # font awesome rule fires on xml too


class TestDiscovery:
    def test_root_is_a_module(self, tmp_path):
        _root, mod = _write_mod(tmp_path)
        found, skipped = discover_modules(mod)
        assert found == [mod] and skipped == []

    def test_nested_modules_are_found(self, tmp_path):
        root, _mod = _write_mod(tmp_path)
        nested_root = root / "nested"
        nested_root.mkdir()
        (nested_root / "inner").mkdir()
        (nested_root / "inner" / "__manifest__.py").write_text(MANIFEST_GOOD, encoding="utf-8")
        found, _skipped = discover_modules(root)
        names = {p.name for p in found}
        assert "demo" in names and "inner" in names

    def test_skip_dirs_pruned(self, tmp_path):
        root, _mod = _write_mod(tmp_path)
        junk = root / ".git"
        junk.mkdir(exist_ok=True)
        (junk / "ghost").mkdir(exist_ok=True)
        (junk / "ghost" / "__manifest__.py").write_text(MANIFEST_GOOD, encoding="utf-8")
        _found, skipped = discover_modules(root)
        assert any(".git" in s for s in skipped)

    def test_is_module_dir(self, tmp_path):
        _root, mod = _write_mod(tmp_path)
        assert is_module_dir(mod)
        empty = tmp_path / "plain"
        empty.mkdir()
        assert not is_module_dir(empty)


class TestScanAddonsEdges:
    def test_missing_root_reported(self, tmp_path):
        res = scan_addons([tmp_path / "missing_root"], "20.0")
        assert any("root does not exist" in e["error"] for e in res.errors)

    def test_root_is_a_file_reported(self, tmp_path):
        f = tmp_path / "notadir.txt"
        f.write_text("x", encoding="utf-8")
        res = scan_addons([f], "20.0")
        assert any("not a directory" in e["error"] for e in res.errors)

    def test_modules_filter_limits(self, tmp_path):
        root, _mod = _write_mod(tmp_path)
        other = root / "other"
        other.mkdir()
        (other / "__manifest__.py").write_text(MANIFEST_GOOD, encoding="utf-8")
        res = scan_addons([root], "20.0", modules=["demo"])
        assert {m.module for m in res.modules} == {"demo"}

    def test_oserror_from_scan_module_is_collected(self, tmp_path, monkeypatch):
        root, _mod = _write_mod(tmp_path)

        def boom(_dir, _target="20.0"):
            raise OSError("disk exploded")

        monkeypatch.setattr(scanner_mod, "scan_module", boom)
        res = scanner_mod.scan_addons([root], "20.0")
        assert any("disk exploded" in e["error"] for e in res.errors)

    def test_counts_aggregate(self, tmp_path):
        root, _mod = _write_mod(tmp_path, manifest=MANIFEST_OLD)
        res = scan_addons([root])
        assert res.counts["modules"] == 1
        assert res.counts["error"] >= 1


class TestGuardedImportScope:
    """Suppression is limited to the try body and ImportError handler body:
    imports in else/finally suites or deferred function bodies keep firing."""

    def test_finally_import_still_reported(self):
        source = (
            "try:\n"
            "    import logging\n"
            "except ImportError:\n"
            "    logging = None\n"
            "finally:\n"
            "    from odoo.http import CORS_MAX_AGE\n"
        )
        rules, _ = _scan(source)
        assert "ODOO20019" in rules, "an import protected by finally only is NOT a compat fallback"

    def test_else_import_still_reported(self):
        source = (
            "try:\n"
            "    import logging\n"
            "except ImportError:\n"
            "    logging = None\n"
            "else:\n"
            "    from odoo.http import CORS_MAX_AGE\n"
        )
        rules, _ = _scan(source)
        assert "ODOO20019" in rules

    def test_deferred_import_in_nested_def_still_reported(self):
        source = (
            "try:\n"
            "    import logging\n"
            "except ImportError:\n"
            "    def handler():\n"
            "        from odoo.http import CORS_MAX_AGE\n"
            "    logging = handler\n"
        )
        rules, _ = _scan(source)
        assert "ODOO20019" in rules, "a deferred import is not protected by the except handler"

    def test_two_branch_fallback_still_suppressed(self):
        source = (
            "try:\n"
            "    from odoo.http import CORS_MAX_AGE\n"
            "except ImportError:\n"
            "    from odoo.http.dispatcher import CORS_MAX_AGE\n"
        )
        rules, _ = _scan(source)
        assert "ODOO20019" not in rules


class TestGuardedImportRuleScoping:
    """Suppression applies only to import-shaped rules that opted in; other
    text rules keep firing on guarded lines."""

    def test_other_text_rule_still_fires_on_guarded_line(self):
        source = (
            "try:\n"
            "    from odoo.http import CORS_MAX_AGE\n"
            "except ImportError:\n"
            "    value = record.datas\n"
        )
        rules, _ = _scan(source)
        assert "ODOO20019" not in rules, "guarded import suppressed"
        assert "ODOO20009" in rules, "unrelated text rule unaffected"

    def test_unguarded_import_still_found(self):
        source = "from odoo.http import CORS_MAX_AGE\n"
        rules, _ = _scan(source)
        assert "ODOO20019" in rules
