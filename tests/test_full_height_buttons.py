"""Full-height Fetch/Pull and Push shortcuts.

The Origin group box (git fetch/pull, reset --hard origin, push) is hidden in
full-height mode, so the two network actions most likely to be needed while
reviewing a diff get dedicated buttons in the main control row. Those buttons
exist only while full height is active and delegate to the same handlers, so
behaviour is identical to the Origin group.

Static (AST) tests cover creation, wiring, layout order, initial visibility
and the toggle hook; a runtime test covers the visibility helper.
"""

import ast
import os
import sys
import types
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)

try:
    from PySide6.QtWidgets import QApplication, QPushButton, QWidget
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


def _parse(relpath):
    with open(os.path.join(ROOT, relpath), encoding="utf-8") as fh:
        return ast.parse(fh.read(), filename=relpath)


def _find_func(tree, name):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    return None


def _dotted(node):
    """Dotted source name for Name/Attribute chains ('self.git_diff_btn')."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    else:
        return ""
    return ".".join(reversed(parts))


def _calls(func, dotted=None):
    """All Call nodes in *func* (optionally filtered by dotted name)."""
    out = []
    for node in ast.walk(func):
        if not isinstance(node, ast.Call):
            continue
        name = _dotted(node.func)
        if dotted is None or name == dotted:
            out.append((node.lineno, name, node))
    return sorted(out)


def _assignments(tree, dotted_name):
    """Assignments whose target is *dotted_name*, as (lineno, node) pairs."""
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if any(_dotted(t) == dotted_name for t in targets):
            out.append((node.lineno, node))
    return sorted(out)


BUTTONS = {
    "self.full_height_fetch_btn": "handle_git_pull",
    "self.full_height_push_btn": "handle_git_push_force",
}


class FullHeightButtonWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = _parse("lib/app_window/ui_mixin.py")

    def test_buttons_created_with_labels(self):
        for dotted, _ in BUTTONS.items():
            found = _assignments(self.tree, dotted)
            self.assertEqual(len(found), 1, f"expected one {dotted} assignment")
            labels = [
                arg.value
                for arg in ast.walk(found[0][1])
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            ]
            self.assertTrue(labels, f"{dotted} must be created with a label")

        fetch = _assignments(self.tree, "self.full_height_fetch_btn")[0][1]
        push = _assignments(self.tree, "self.full_height_push_btn")[0][1]
        self.assertIn("git fetch/pull", [a.value for a in ast.walk(fetch)
                                        if isinstance(a, ast.Constant)])
        self.assertIn("git push [--force]", [a.value for a in ast.walk(push)
                                             if isinstance(a, ast.Constant)])

    def test_buttons_delegate_to_origin_group_handlers(self):
        for dotted, handler in BUTTONS.items():
            connects = _calls(self.tree, f"{dotted}.clicked.connect")
            self.assertEqual(len(connects), 1, f"{dotted} must be connected once")
            slot = connects[0][2].args[0]
            self.assertEqual(_dotted(slot), f"self.{handler}")

    def test_added_to_controls_layout_before_git_diff(self):
        calls = _calls(self.tree, "controls_layout.addWidget")
        order = [_dotted(n.args[0]) for _, _, n in calls]
        diff = order.index("self.git_diff_btn")
        self.assertEqual(order[diff - 2], "self.full_height_fetch_btn")
        self.assertEqual(order[diff - 1], "self.full_height_push_btn")

    def test_hidden_at_startup(self):
        for dotted in BUTTONS:
            calls = _calls(self.tree, f"{dotted}.setVisible")
            self.assertTrue(calls, f"{dotted} must be hidden initially")
            first = calls[0][2]
            self.assertIsInstance(first.args[0], ast.Constant)
            self.assertIs(first.args[0].value, False)

    def test_toggle_updates_button_visibility(self):
        toggle = _find_func(self.tree, "_toggle_full_diff_view")
        called = [_dotted(n.func) for n in ast.walk(toggle) if isinstance(n, ast.Call)]
        self.assertIn("self._update_full_height_network_buttons", called)

        helper = _find_func(self.tree, "_update_full_height_network_buttons")
        self.assertIsNotNone(helper, "missing _update_full_height_network_buttons")
        visibility_calls = [
            n for n in ast.walk(helper)
            if isinstance(n, ast.Call) and _dotted(n.func).endswith(".setVisible")
        ]
        self.assertEqual(len(visibility_calls), 1)
        self.assertEqual(_dotted(visibility_calls[0].args[0]), "self._full_diff_view")


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class FullHeightButtonRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def _stub(self):
        container = QWidget()  # never shown: isHidden() reports explicit state
        stub = types.SimpleNamespace(
            _full_diff_view=False,
            full_height_fetch_btn=QPushButton("Fetch/Pull", container),
            full_height_push_btn=QPushButton("Push", container),
        )
        stub.container = container  # keep the parent alive for the test
        return stub

    def test_visibility_follows_full_height_state(self):
        from lib.app_window.ui_mixin import UIMixin

        stub = self._stub()
        for btn in (stub.full_height_fetch_btn, stub.full_height_push_btn):
            btn.setVisible(False)

        UIMixin._update_full_height_network_buttons(stub)
        self.assertTrue(stub.full_height_fetch_btn.isHidden())
        self.assertTrue(stub.full_height_push_btn.isHidden())

        stub._full_diff_view = True
        UIMixin._update_full_height_network_buttons(stub)
        self.assertFalse(stub.full_height_fetch_btn.isHidden())
        self.assertFalse(stub.full_height_push_btn.isHidden())

        stub._full_diff_view = False
        UIMixin._update_full_height_network_buttons(stub)
        self.assertTrue(stub.full_height_fetch_btn.isHidden())
        self.assertTrue(stub.full_height_push_btn.isHidden())


if __name__ == "__main__":
    unittest.main()
