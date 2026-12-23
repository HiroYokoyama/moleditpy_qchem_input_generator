"""The dialog must write the molecule as it is now, not the first one it saw."""

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from rdkit import Chem
from rdkit.Chem import AllChem

import qchem_input_generator as plugin
from qchem_input_generator.dialog import atoms_from_mol, atoms_to_text


def _embedded(smiles):
    mol = Chem.AddHs(Chem.MolFromSmiles(smiles))
    AllChem.EmbedMolecule(mol, randomSeed=42)
    return mol


class FakeContext:
    def __init__(self):
        self.windows = {}
        self.current_molecule = None
        self.current_file = None

    def get_current_file(self):
        return self.current_file

    def add_export_action(self, label, callback):
        self.open = callback

    def get_main_window(self):
        return None

    def get_window(self, window_id):
        return self.windows.get(window_id)

    def register_window(self, window_id, window):
        self.windows[window_id] = window

    def dialog(self):
        return self.windows[plugin.WINDOW_ID]


@pytest.fixture(scope="module")
def app():
    # One application for all tests: dropping it between tests while windows
    # still exist can crash Python when it exits.
    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()


@pytest.fixture
def context(app, monkeypatch):
    ctx = FakeContext()
    monkeypatch.setattr(plugin, "_context", None)
    plugin.initialize(ctx)
    ctx.current_molecule = _embedded("O")
    ctx.open()
    yield ctx
    dialog = ctx.windows.pop(plugin.WINDOW_ID)
    dialog.close()
    dialog.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def _activate(dialog):
    QApplication.sendEvent(dialog, QEvent(QEvent.Type.WindowActivate))


def _molecule_block(dialog):
    lines = dialog.preview_edit.toPlainText().splitlines()
    return lines[1], [line.split()[0] for line in lines[2 : lines.index("$end")]]


WATER = ("0 1", ["O", "H", "H"])
AMMONIUM = ("1 1", ["N", "H", "H", "H", "H"])
METHYL = ("0 2", ["C", "H", "H", "H"])


def test_closed_window_opens_with_the_new_molecule(context):
    dialog = context.dialog()
    assert _molecule_block(dialog) == WATER
    dialog.method_combo.setCurrentText("PBE0")
    dialog.close()

    context.current_molecule = _embedded("[NH4+]")
    context.open()

    dialog = context.dialog()
    assert dialog.isVisible()
    assert _molecule_block(dialog) == AMMONIUM
    assert "METHOD PBE0" in dialog.preview_edit.toPlainText()  # settings are kept


def test_reopened_window_forgets_what_was_typed_for_the_old_molecule(context):
    dialog = context.dialog()
    dialog.charge_spin.setValue(2)
    dialog.atoms_edit.setPlainText("He 0 0 0")
    dialog.close()
    context.current_molecule = _embedded("[CH3]")
    context.open()
    assert _molecule_block(dialog) == METHYL
    assert dialog.unrestricted_check.isChecked()

    dialog.close()
    context.current_molecule = None
    context.open()
    assert dialog.atoms_edit.toPlainText() == ""
    assert not dialog.unrestricted_check.isChecked()


def test_reopened_window_keeps_everything_for_the_same_molecule(context):
    dialog = context.dialog()
    dialog.charge_spin.setValue(1)
    dialog.multiplicity_spin.setValue(2)
    dialog.close()
    context.open()
    assert _molecule_block(context.dialog()) == ("1 2", ["O", "H", "H"])


def test_open_window_follows_an_edit(context):
    dialog = context.dialog()
    context.current_molecule = _embedded("[NH4+]")
    _activate(dialog)
    assert _molecule_block(dialog) == AMMONIUM
    assert dialog.molecule_note.isHidden()


def test_choosing_the_menu_item_again_updates_an_open_window(context):
    dialog = context.dialog()
    context.current_molecule = _embedded("[NH4+]")
    context.open()
    assert context.dialog() is dialog
    assert _molecule_block(dialog) == AMMONIUM


def test_open_window_keeps_typed_charge_and_says_so(context):
    dialog = context.dialog()
    dialog.charge_spin.setValue(1)
    dialog.multiplicity_spin.setValue(2)
    context.current_molecule = _embedded("N")
    _activate(dialog)
    assert _molecule_block(dialog) == ("1 2", ["N", "H", "H", "H"])
    assert "check them" in dialog.molecule_note.text()
    _activate(dialog)
    assert not dialog.molecule_note.isHidden()  # stays until it is dealt with
    dialog.multiplicity_spin.setValue(1)
    assert dialog.molecule_note.isHidden()


def test_open_window_keeps_a_hand_edited_atom_list_and_says_so(context):
    dialog = context.dialog()
    water = context.current_molecule
    dialog.atoms_edit.setPlainText("He 0 0 0")
    context.current_molecule = _embedded("[NH4+]")
    _activate(dialog)
    assert _molecule_block(dialog) == ("0 1", ["He"])
    assert "edited by hand" in dialog.molecule_note.text()
    context.current_molecule = water
    _activate(dialog)
    assert dialog.molecule_note.isHidden()


def test_open_window_says_when_the_molecule_is_gone(context):
    dialog = context.dialog()
    context.current_molecule = None
    _activate(dialog)
    assert _molecule_block(dialog) == WATER
    assert "no 3D molecule" in dialog.molecule_note.text()


def test_save_writes_the_molecule_as_it_is_now(context, monkeypatch, tmp_path):
    dialog = context.dialog()
    target = tmp_path / "job.in"
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args: (str(target), "")
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    context.current_molecule.GetConformer().SetAtomPosition(0, (0.0, 0.0, 9.5))
    dialog.save_input()
    text = target.read_text(encoding="utf-8")
    assert "O 0.000000 0.000000 9.500000" in text
    assert atoms_to_text(atoms_from_mol(context.current_molecule)) in text


def test_heavy_element_gets_its_ecp_in_the_dialog(context):
    dialog = context.dialog()
    assert "ECP" not in dialog.preview_edit.toPlainText()
    context.current_molecule = _embedded("CI")
    _activate(dialog)
    assert "BASIS def2-SVP\n   ECP def2-ecp\n" in dialog.preview_edit.toPlainText()


def test_save_suggests_the_name_of_the_open_file(context, monkeypatch):
    suggested = []
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda parent, title, name, *args: (suggested.append(name), ("", ""))[1],
    )
    dialog = context.dialog()
    dialog.save_input()
    context.current_file = "C:/work/ethanol.v2.pmeprj"
    context.open()
    dialog.save_input()
    assert suggested == ["qchem_job.in", "ethanol.v2.in"]


def test_frozen_core_box_offers_an_all_electron_run(context):
    dialog = context.dialog()
    dialog.method_combo.setCurrentText("MP2")
    written = []
    for index in range(dialog.frozen_core_combo.count()):
        dialog.frozen_core_combo.setCurrentIndex(index)
        written.append(
            [
                line.split()[1]
                for line in dialog.preview_edit.toPlainText().splitlines()
                if "N_FROZEN_CORE" in line
            ]
        )
    assert written == [[], ["fc"], ["0"], ["1"]]


def test_state_boxes_follow_the_multiplicity(context):
    dialog = context.dialog()
    dialog.method_combo.setCurrentText("EOM-CCSD")
    dialog.ee_singlets_spin.setValue(3)
    assert "EE_SINGLETS 3" in dialog.preview_edit.toPlainText()
    dialog.multiplicity_spin.setValue(3)
    assert not dialog.ee_singlets_spin.isEnabled()
    dialog.ee_states_spin.setValue(2)
    text = dialog.preview_edit.toPlainText()
    assert "EE_STATES 2" in text and "EE_SINGLETS" not in text


def test_transition_state_note_is_shown(context):
    dialog = context.dialog()
    assert dialog.job_note.isHidden()
    dialog.jobtype_combo.setCurrentText("TS")
    assert not dialog.job_note.isHidden()
