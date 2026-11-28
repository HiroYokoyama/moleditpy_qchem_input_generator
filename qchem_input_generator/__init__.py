"""Plugin entry points and metadata for the Q-Chem Input Generator plugin."""

PLUGIN_NAME = "Q-Chem Input Generator"
PLUGIN_VERSION = "0.1.0"
PLUGIN_AUTHOR = "HiroYokoyama"
PLUGIN_DESCRIPTION = (
    "Generates input files for Q-Chem quantum chemistry calculations."
)
PLUGIN_CATEGORY = "Export"
PLUGIN_TAGS = ["DFT", "Generator"]
PLUGIN_SUPPORTED_MOLEDITPY_VERSION = ">=5.0.0, <6.0.0"
PLUGIN_SUPPORTED_PYTHON_VERSION = ">=3.9, <3.15"
PLUGIN_DEPENDENCIES = ["rdkit", "PySide6-Essentials"]
PLUGIN_LICENSE = "LGPL-3.0-or-later"

WINDOW_ID = "qchem_input_generator"

_context = None  # Stored from initialize() so run() can use the registry API


def _open_dialog(mw):
    """Open the dialog (modeless, reusing an already-open window)."""
    if _context is not None:
        mw = _context.get_main_window()
        existing = _context.get_window(WINDOW_ID)
        if existing is not None:
            try:
                existing.show()
                existing.raise_()
                existing.activateWindow()
                return
            except (RuntimeError, AttributeError):
                pass

    # The sibling generators read the molecule as the host's RDKit mol:
    # context.current_molecule when the plugin API is present, else the
    # main window's current_mol.
    mol = None
    if _context is not None:
        try:
            mol = _context.current_molecule
        except Exception:  # host API guard
            mol = None
    if mol is None:
        mol = getattr(mw, "current_mol", None)
    filename = getattr(mw, "current_file_path", None)

    from .dialog import QChemInputDialog

    win = QChemInputDialog(mw, mol=mol, filename=filename)
    if _context is not None:
        _context.register_window(WINDOW_ID, win)
    win.show()
    win.raise_()
    win.activateWindow()


def initialize(context):
    """Initialize the Q-Chem Input Generator plugin: Export menu entry."""
    global _context
    _context = context

    def show_dialog():
        _open_dialog(context.get_main_window())

    context.add_export_action("Q-Chem Input...", show_dialog)


def run(main_window):
    """Entry point for the host's automatic Plugins-menu item.

    Safe alongside the entry registered in initialize(): that one goes
    to the Export menu, while a module exposing ``run`` is listed under
    Plugins, so the two do not collide.
    """
    _open_dialog(main_window)
