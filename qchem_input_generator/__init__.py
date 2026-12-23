"""Plugin entry points and metadata for the Q-Chem Input Generator plugin."""

PLUGIN_NAME = "Q-Chem Input Generator"
PLUGIN_VERSION = "0.1.4"
PLUGIN_AUTHOR = "HiroYokoyama"
PLUGIN_DESCRIPTION = (
    "Generates input files for Q-Chem quantum chemistry calculations."
)
PLUGIN_CATEGORY = "Export"
PLUGIN_TAGS = ["DFT", "Generator"]
PLUGIN_SUPPORTED_MOLEDITPY_VERSION = ">=5.0.0, <6.0.0"
PLUGIN_SUPPORTED_PYTHON_VERSION = ">=3.9"
PLUGIN_DEPENDENCIES = ["rdkit", "PySide6-Essentials"]
PLUGIN_LICENSE = "LGPL-3.0-or-later"

WINDOW_ID = "qchem_input_generator"

_context = None  # Stored from initialize() so run() can use the registry API


def _current_file(mw):
    """Return the path of the open file, or None."""
    for owner, name in ((_context, "get_current_file"), (mw, "get_current_file_path")):
        getter = getattr(owner, name, None)
        if callable(getter):
            return getter()
    return None


def _open_dialog(mw):
    """Open the dialog (modeless, reusing the window of this session)."""
    if _context is not None:
        mw = _context.get_main_window()

    # The sibling generators read the molecule as the host's RDKit mol:
    # context.current_molecule when the plugin API is present, else the
    # main window's current_mol.
    def get_molecule():
        mol = None
        if _context is not None:
            try:
                mol = _context.current_molecule
            except Exception:  # host API guard
                mol = None
        if mol is None:
            mol = getattr(mw, "current_mol", None)
        return mol

    filename = _current_file(mw)

    if _context is not None:
        existing = _context.get_window(WINDOW_ID)
        if existing is not None:
            try:
                # Closing only hides the window. Its settings are kept, but
                # it must not come back with the molecule it was closed with.
                reopened = not existing.isVisible()
                existing.filename = filename
                # An open window may be active already, so raising it is no
                # event that would make it look at the molecule.
                existing.follow_molecule(reopened=reopened)
                existing.show()
                existing.raise_()
                existing.activateWindow()
                return
            except (RuntimeError, AttributeError):
                pass

    from .dialog import QChemInputDialog

    win = QChemInputDialog(
        mw, mol=get_molecule(), filename=filename, get_molecule=get_molecule
    )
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
