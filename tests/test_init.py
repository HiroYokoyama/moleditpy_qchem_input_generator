"""Tests for the plugin package metadata and initialize() wiring."""

import qchem_input_generator as plugin


class FakeContext:
    def __init__(self):
        self.export_actions = {}
        self.windows = {}
        self.current_molecule = None

    def add_export_action(self, label, callback):
        self.export_actions[label] = callback

    def get_main_window(self):
        return None

    def get_window(self, window_id):
        return self.windows.get(window_id)

    def register_window(self, window_id, window):
        self.windows[window_id] = window


def test_metadata():
    assert plugin.PLUGIN_NAME == "Q-Chem Input Generator"
    assert plugin.PLUGIN_VERSION == "0.1.0"
    assert plugin.PLUGIN_LICENSE == "LGPL-3.0-or-later"
    assert plugin.PLUGIN_CATEGORY == "Export"
    assert plugin.PLUGIN_SUPPORTED_MOLEDITPY_VERSION == ">=5.0.0, <6.0.0"
    assert "rdkit" in plugin.PLUGIN_DEPENDENCIES


def test_initialize_registers_export_action():
    context = FakeContext()
    plugin.initialize(context)
    assert "Q-Chem Input..." in context.export_actions
    assert callable(context.export_actions["Q-Chem Input..."])
