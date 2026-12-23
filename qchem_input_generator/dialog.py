"""PySide6 dialog for the Q-Chem Input Generator plugin.

Layout and flow follow the house style of the other non-Pro input
generators (Psi4 / NWChem / MOPAC single-file plugins and the CP2K
package plugin): grouped settings, a live-updating preview, the
molecule taken from the host as an RDKit mol, and a save flow whose
default file name derives from the currently open file.
"""

import logging
import os

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from rdkit import Chem

from . import PLUGIN_NAME
from .generator import (
    BASES,
    DISPERSIONS,
    EE_METHODS,
    ECPS,
    JOBTYPES,
    METHODS,
    PCM_THEORIES,
    POP_MULLIKEN_CHOICES,
    SMD_SOLVENTS,
    QChemSettings,
    generate_input,
    is_ghost_label,
    job_notes,
)

#: Labels of the frozen core box. Q-Chem 5.0 and later freeze the core when
#: N_FROZEN_CORE is not given.
FROZEN_CORE_DEFAULT = "Q-Chem default (core frozen since 5.0)"
FROZEN_CORE_FC = "Freeze all core orbitals (fc)"
FROZEN_CORE_NONE = "All electrons correlated (0)"
FROZEN_CORE_COUNT = "Number of orbitals"

logger = logging.getLogger(__name__)


def parse_atoms_text(text):
    """Parse 'El x y z' lines into (symbol, x, y, z) tuples."""
    atoms = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        parts = line.split()
        if not parts:
            continue
        if len(parts) != 4:
            raise ValueError(f"Line {lineno}: expected 'El x y z', got {line!r}")
        symbol = parts[0]
        try:
            x, y, z = (float(parts[1]), float(parts[2]), float(parts[3]))
        except ValueError:
            raise ValueError(f"Line {lineno}: coordinates must be numbers") from None
        atoms.append((symbol, x, y, z))
    return atoms


def atoms_to_text(atoms):
    return "\n".join(f"{s} {x:.6f} {y:.6f} {z:.6f}" for s, x, y, z in atoms)


def atom_symbol(atom):
    """Element of an RDKit atom, or its label when it is a ghost atom."""
    if atom.HasProp("custom_symbol"):
        label = atom.GetProp("custom_symbol").strip()
        if is_ghost_label(label):
            return label
    return atom.GetSymbol()


def atoms_from_mol(mol):
    """Extract (symbol, x, y, z) tuples from an RDKit molecule.

    This is how the sibling generators read the host's current
    molecule (``mw.current_mol`` / ``context.current_molecule``):
    symbols from the atoms, coordinates from the (first) conformer.
    Returns an empty list when there is no molecule or conformer.
    """
    if mol is None:
        return []
    try:
        conformer = mol.GetConformer()
        atoms = []
        for i in range(mol.GetNumAtoms()):
            pos = conformer.GetAtomPosition(i)
            atoms.append((atom_symbol(mol.GetAtomWithIdx(i)), pos.x, pos.y, pos.z))
        return atoms
    except Exception:
        logger.debug("Could not read atoms from RDKit molecule", exc_info=True)
        return []


def charge_mult_from_mol(mol):
    """Derive (charge, multiplicity) from an RDKit molecule.

    Same derivation as the Psi4/NWChem/MOPAC generators: formal charge
    for the charge, and radical electrons (with an electron-parity
    fix-up) for the multiplicity, so e.g. triplet O2 is not written as
    a singlet. Returns None when it cannot be derived.
    """
    if mol is None:
        return None
    try:
        charge = Chem.GetFormalCharge(mol)
        total_electrons = 0
        unpaired = 0
        for atom in mol.GetAtoms():
            if is_ghost_label(atom_symbol(atom)):
                continue  # neither nucleus nor electrons
            total_electrons += atom.GetAtomicNum()
            unpaired += atom.GetNumRadicalElectrons()
        total_electrons -= charge
        if (total_electrons - unpaired) % 2 != 0:
            unpaired = unpaired + 1 if unpaired == 0 else unpaired - 1
        return charge, unpaired + 1
    except Exception:
        logger.debug("Could not derive charge/multiplicity", exc_info=True)
        return None


def molecule_state(mol):
    """What the input takes from a molecule, to notice that it changed."""
    return atoms_from_mol(mol), charge_mult_from_mol(mol)


def _spin(minimum, maximum, value=0, special=None):
    spin = QSpinBox()
    spin.setRange(minimum, maximum)
    spin.setValue(value)
    if special is not None:
        spin.setSpecialValueText(special)
    return spin


class QChemInputDialog(QDialog):
    """Dialog that builds a Q-Chem input file from the current settings."""

    def __init__(self, parent=None, mol=None, filename=None, get_molecule=None):
        super().__init__(parent)
        self.setWindowTitle(PLUGIN_NAME)
        self.resize(600, 700)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMinMaxButtonsHint)
        self.setSizeGripEnabled(True)
        self.filename = filename
        self._get_molecule = get_molecule
        self._loading = False
        self._charge_mult_typed = False
        self._unrestricted_typed = False
        self._charge_mult_note = ""
        self._generation_error = None

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._build_calculation_tab(), "Calculation")
        tabs.addTab(self._build_correlation_tab(), "Correlation / ECP")
        tabs.addTab(self._build_solvent_tab(), "Solvent / Excited / Output")
        layout.addWidget(tabs)

        atoms_group = QGroupBox("Atoms (element x y z, angstrom)")
        atoms_layout = QVBoxLayout(atoms_group)
        self.atoms_edit = QPlainTextEdit()
        self.atoms_edit.setFont(QFont("Courier New", 9))
        atoms_layout.addWidget(self.atoms_edit)
        self.molecule_note = QLabel("")
        self.molecule_note.setWordWrap(True)
        self.molecule_note.setStyleSheet("color: #b35900;")
        self.molecule_note.hide()
        atoms_layout.addWidget(self.molecule_note)
        layout.addWidget(atoms_group)

        preview_group = QGroupBox("Preview")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setFont(QFont("Courier New", 9))
        preview_layout.addWidget(self.preview_edit)
        self.job_note = QLabel("")
        self.job_note.setWordWrap(True)
        self.job_note.setStyleSheet("color: #b35900;")
        self.job_note.hide()
        preview_layout.addWidget(self.job_note)
        layout.addWidget(preview_group, 1)

        btn_layout = QHBoxLayout()
        self.btn_save = QPushButton("Save Input File...")
        self.btn_save.setStyleSheet("font-weight: bold; padding: 5px;")
        self.btn_save.clicked.connect(self.save_input)
        btn_layout.addWidget(self.btn_save)
        btn_layout.addStretch()
        close_box = QDialogButtonBox(QDialogButtonBox.Close)
        close_box.rejected.connect(self.reject)
        btn_layout.addWidget(close_box)
        layout.addLayout(btn_layout)

        self._connect_live_preview()
        self._load_molecule(mol)

    # -- tabs ---------------------------------------------------------

    def _build_calculation_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        calc_group = QGroupBox("Calculation Settings")
        form = QFormLayout(calc_group)
        self.jobtype_combo = QComboBox()
        self.jobtype_combo.addItems(JOBTYPES)
        form.addRow("Job type:", self.jobtype_combo)
        self.method_combo = QComboBox()
        self.method_combo.addItems(list(METHODS))
        self.method_combo.setCurrentText("B3LYP")
        form.addRow("Method:", self.method_combo)
        self.basis_combo = QComboBox()
        self.basis_combo.addItems(list(BASES))
        self.basis_combo.setCurrentText("def2-SVP")
        form.addRow("Basis:", self.basis_combo)
        self.dispersion_combo = QComboBox()
        self.dispersion_combo.addItems(list(DISPERSIONS))
        form.addRow("Dispersion (DFT_D):", self.dispersion_combo)
        layout.addWidget(calc_group)

        mol_group = QGroupBox("Molecular State")
        mol_layout = QHBoxLayout(mol_group)
        self.charge_spin = _spin(-20, 20)
        self.multiplicity_spin = _spin(1, 12, 1)
        self.unrestricted_check = QCheckBox("Unrestricted (open shell)")
        mol_layout.addWidget(QLabel("Charge:"))
        mol_layout.addWidget(self.charge_spin)
        mol_layout.addWidget(QLabel("Multiplicity:"))
        mol_layout.addWidget(self.multiplicity_spin)
        mol_layout.addWidget(self.unrestricted_check)
        mol_layout.addStretch()
        layout.addWidget(mol_group)

        scf_group = QGroupBox("SCF Controls (0 = Q-Chem default)")
        scf_form = QFormLayout(scf_group)
        self.max_scf_cycles_spin = _spin(0, 1000, 0, "default")
        scf_form.addRow("MAX_SCF_CYCLES:", self.max_scf_cycles_spin)
        self.scf_convergence_spin = _spin(0, 14, 0, "default")
        scf_form.addRow("SCF_CONVERGENCE:", self.scf_convergence_spin)
        self.thresh_spin = _spin(0, 16, 0, "default")
        scf_form.addRow("THRESH:", self.thresh_spin)
        layout.addWidget(scf_group)

        layout.addStretch()
        return tab

    def _build_correlation_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        corr_group = QGroupBox("Correlated Methods (MP2 / RI-MP2 / CC / ADC)")
        form = QFormLayout(corr_group)
        self.aux_basis_combo = QComboBox()
        self.aux_basis_combo.addItems(["auto", "none"])
        form.addRow("RI-MP2 AUX_BASIS:", self.aux_basis_combo)
        self.frozen_core_combo = QComboBox()
        self.frozen_core_combo.addItems(
            [FROZEN_CORE_DEFAULT, FROZEN_CORE_FC, FROZEN_CORE_NONE, FROZEN_CORE_COUNT]
        )
        form.addRow("Frozen core (N_FROZEN_CORE):", self.frozen_core_combo)
        self.frozen_count_spin = _spin(1, 100, 1)
        self.frozen_count_spin.setEnabled(False)
        form.addRow("Frozen core count:", self.frozen_count_spin)
        self.ee_singlets_spin = _spin(0, 50, 0, "off")
        form.addRow("EE_SINGLETS (EOM-CCSD/ADC(2)):", self.ee_singlets_spin)
        self.ee_triplets_spin = _spin(0, 50, 0, "off")
        form.addRow("EE_TRIPLETS (EOM-CCSD/ADC(2)):", self.ee_triplets_spin)
        self.ee_states_spin = _spin(0, 50, 0, "off")
        self.ee_states_spin.setEnabled(False)
        form.addRow("EE_STATES (open shell):", self.ee_states_spin)
        layout.addWidget(corr_group)

        ecp_group = QGroupBox("Effective Core Potentials")
        ecp_form = QFormLayout(ecp_group)
        self.ecp_combo = QComboBox()
        self.ecp_combo.addItems(list(ECPS))
        ecp_form.addRow("ECP:", self.ecp_combo)
        layout.addWidget(ecp_group)

        gen_group = QGroupBox("User-defined blocks (BASIS GEN / ECP GEN only)")
        gen_layout = QVBoxLayout(gen_group)
        gen_layout.addWidget(QLabel("$basis block contents:"))
        self.basis_text_edit = QPlainTextEdit()
        self.basis_text_edit.setFont(QFont("Courier New", 9))
        self.basis_text_edit.setMaximumHeight(90)
        gen_layout.addWidget(self.basis_text_edit)
        gen_layout.addWidget(QLabel("$ecp block contents:"))
        self.ecp_text_edit = QPlainTextEdit()
        self.ecp_text_edit.setFont(QFont("Courier New", 9))
        self.ecp_text_edit.setMaximumHeight(90)
        gen_layout.addWidget(self.ecp_text_edit)
        layout.addWidget(gen_group)

        layout.addStretch()
        return tab

    def _build_solvent_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        solvent_group = QGroupBox("Solvent")
        form = QFormLayout(solvent_group)
        self.solvent_combo = QComboBox()
        self.solvent_combo.addItems(["none", "pcm", "smd"])
        form.addRow("Solvent model:", self.solvent_combo)
        self.pcm_theory_combo = QComboBox()
        self.pcm_theory_combo.addItems(list(PCM_THEORIES))
        form.addRow("PCM theory:", self.pcm_theory_combo)
        self.dielectric_spin = QDoubleSpinBox()
        self.dielectric_spin.setRange(1.0, 200.0)
        self.dielectric_spin.setDecimals(2)
        self.dielectric_spin.setValue(78.39)
        form.addRow("PCM dielectric:", self.dielectric_spin)
        self.optical_dielectric_spin = QDoubleSpinBox()
        self.optical_dielectric_spin.setRange(1.0, 200.0)
        self.optical_dielectric_spin.setDecimals(4)
        self.optical_dielectric_spin.setValue(1.78)
        self.optical_dielectric_spin.setToolTip(
            "Square of the refractive index, 1.78 for water. Written with TDDFT "
            "roots only: vertical excitation energies in PCM depend on it."
        )
        form.addRow("PCM optical dielectric (TDDFT):", self.optical_dielectric_spin)
        self.smd_solvent_combo = QComboBox()
        self.smd_solvent_combo.addItems(list(SMD_SOLVENTS))
        form.addRow("SMD solvent:", self.smd_solvent_combo)
        layout.addWidget(solvent_group)

        tddft_group = QGroupBox("TDDFT (CIS)")
        tddft_form = QFormLayout(tddft_group)
        self.tddft_spin = _spin(0, 50, 0, "off")
        tddft_form.addRow("TDDFT roots (CIS_N_ROOTS):", self.tddft_spin)
        self.rpa_check = QCheckBox("Full TDDFT (RPA); off = TDA")
        self.rpa_check.setChecked(True)
        tddft_form.addRow("", self.rpa_check)
        layout.addWidget(tddft_group)

        output_group = QGroupBox("Population / Output")
        output_form = QFormLayout(output_group)
        self.pop_mulliken_combo = QComboBox()
        self.pop_mulliken_combo.addItems(list(POP_MULLIKEN_CHOICES))
        output_form.addRow("POP_MULLIKEN:", self.pop_mulliken_combo)
        self.print_orbitals_spin = _spin(0, 100, 0, "off")
        output_form.addRow("PRINT_ORBITALS (n virtuals):", self.print_orbitals_spin)
        self.molden_check = QCheckBox("Write Molden file (MOLDEN_FORMAT)")
        output_form.addRow("", self.molden_check)
        layout.addWidget(output_group)

        layout.addStretch()
        return tab

    # -- molecule -------------------------------------------------------

    def _load_molecule(self, mol, keep_typed=False):
        """Fill in atoms, charge and multiplicity from *mol*.

        With *keep_typed*, a charge, multiplicity or Unrestricted box that
        the user has set stays as it is.
        """
        self.mol = mol
        self._loaded_state = molecule_state(mol)
        atoms, derived = self._loaded_state
        if not keep_typed:
            self._charge_mult_typed = False
            self._unrestricted_typed = False
        self._loading = True
        try:
            self.atoms_edit.setPlainText(atoms_to_text(atoms))
            if not self._charge_mult_typed:
                charge, multiplicity = derived if derived is not None else (0, 1)
                self.charge_spin.setValue(charge)
                self.multiplicity_spin.setValue(multiplicity)
                if not self._unrestricted_typed:
                    self.unrestricted_check.setChecked(multiplicity > 1)
        finally:
            self._loading = False
        self._loaded_atoms_text = self.atoms_edit.toPlainText()
        self._charge_mult_note = (
            "The molecule has changed. Charge and multiplicity are still the "
            "ones you typed: check them."
            if self._charge_mult_typed
            else ""
        )
        self._show_note(self._charge_mult_note)
        self.update_preview()

    def follow_molecule(self, reopened=False):
        """Take over the host's molecule if it is not the one shown any more.

        Nothing tells the dialog about an edit in the main window, so this
        runs when the window becomes active and before saving. *reopened*:
        the window had been closed, so a new molecule starts from its own
        charge and multiplicity.
        """
        if self._get_molecule is None:
            return
        mol = self._get_molecule()
        state = molecule_state(mol)
        if state == self._loaded_state:
            self._show_note(self._charge_mult_note)
        elif reopened:
            self._load_molecule(mol)
        elif not state[0]:
            self._show_note(
                "MoleditPy has no 3D molecule now. The atoms above are the earlier ones."
            )
        elif self.atoms_edit.toPlainText() != self._loaded_atoms_text:
            self._show_note(
                "The molecule in MoleditPy has changed, but this atom list was "
                "edited by hand and is kept. Close and open this window again "
                "to load the new molecule."
            )
        else:
            self._load_molecule(mol, keep_typed=True)

    def _show_note(self, text):
        self.molecule_note.setText(text)
        self.molecule_note.setVisible(bool(text))

    def _on_charge_mult_changed(self):
        if not self._loading:
            self._charge_mult_typed = True
            if self._charge_mult_note:
                self._charge_mult_note = ""
                self._show_note("")

    def _on_unrestricted_changed(self):
        if not self._loading:
            self._unrestricted_typed = True

    def event(self, event):
        """Coming back from the main window: show the molecule as it is now."""
        handled = super().event(event)
        if (
            event.type() == QEvent.Type.WindowActivate
            and hasattr(self, "_loaded_state")
            and self.isVisible()
        ):
            self.follow_molecule()
        return handled

    # -- wiring ---------------------------------------------------------

    def _connect_live_preview(self):
        for combo in (
            self.jobtype_combo,
            self.method_combo,
            self.basis_combo,
            self.dispersion_combo,
            self.aux_basis_combo,
            self.ecp_combo,
            self.solvent_combo,
            self.pcm_theory_combo,
            self.smd_solvent_combo,
            self.pop_mulliken_combo,
            self.frozen_core_combo,
        ):
            combo.currentIndexChanged.connect(self.update_preview)
        for spin in (
            self.charge_spin,
            self.multiplicity_spin,
            self.tddft_spin,
            self.max_scf_cycles_spin,
            self.scf_convergence_spin,
            self.thresh_spin,
            self.frozen_count_spin,
            self.ee_singlets_spin,
            self.ee_triplets_spin,
            self.ee_states_spin,
            self.print_orbitals_spin,
        ):
            spin.valueChanged.connect(self.update_preview)
        self.dielectric_spin.valueChanged.connect(self.update_preview)
        self.optical_dielectric_spin.valueChanged.connect(self.update_preview)
        for check in (
            self.unrestricted_check,
            self.rpa_check,
            self.molden_check,
        ):
            check.toggled.connect(self.update_preview)
        self.charge_spin.valueChanged.connect(self._on_charge_mult_changed)
        self.multiplicity_spin.valueChanged.connect(self._on_charge_mult_changed)
        self.unrestricted_check.toggled.connect(self._on_unrestricted_changed)
        self.atoms_edit.textChanged.connect(self.update_preview)
        self.basis_text_edit.textChanged.connect(self.update_preview)
        self.ecp_text_edit.textChanged.connect(self.update_preview)

    def current_settings(self):
        method = self.method_combo.currentText()
        frozen_core = self.frozen_core_combo.currentText()
        # States typed for one kind of shell are not carried to the other.
        open_shell = self.multiplicity_spin.value() > 1
        singlets, triplets, states = (
            self.ee_singlets_spin.value(),
            self.ee_triplets_spin.value(),
            self.ee_states_spin.value(),
        )
        if method in EE_METHODS:
            if open_shell:
                singlets = triplets = 0
            else:
                states = 0
        return QChemSettings(
            jobtype=self.jobtype_combo.currentText(),
            method=method,
            basis=self.basis_combo.currentText(),
            charge=self.charge_spin.value(),
            multiplicity=self.multiplicity_spin.value(),
            unrestricted=self.unrestricted_check.isChecked(),
            dispersion=self.dispersion_combo.currentText(),
            solvent=self.solvent_combo.currentText(),
            pcm_dielectric=self.dielectric_spin.value(),
            pcm_optical_dielectric=self.optical_dielectric_spin.value(),
            pcm_theory=self.pcm_theory_combo.currentText(),
            smd_solvent=self.smd_solvent_combo.currentText(),
            tddft_nroots=self.tddft_spin.value(),
            tddft_rpa=self.rpa_check.isChecked(),
            max_scf_cycles=self.max_scf_cycles_spin.value(),
            scf_convergence=self.scf_convergence_spin.value(),
            thresh=self.thresh_spin.value(),
            aux_basis=self.aux_basis_combo.currentText(),
            frozen_core_fc=frozen_core == FROZEN_CORE_FC,
            frozen_core_count=(
                self.frozen_count_spin.value() if frozen_core == FROZEN_CORE_COUNT else 0
            ),
            all_electron=frozen_core == FROZEN_CORE_NONE,
            ee_singlets=singlets,
            ee_triplets=triplets,
            ee_states=states,
            ecp=self.ecp_combo.currentText(),
            ecp_text=self.ecp_text_edit.toPlainText(),
            basis_text=self.basis_text_edit.toPlainText(),
            pop_mulliken=self.pop_mulliken_combo.currentText(),
            print_orbitals=self.print_orbitals_spin.value(),
            molden_format=self.molden_check.isChecked(),
        )

    def build_input(self):
        atoms = parse_atoms_text(self.atoms_edit.toPlainText())
        return generate_input(self.current_settings(), atoms)

    def update_preview(self):
        self._generation_error = None
        self.frozen_count_spin.setEnabled(
            self.frozen_core_combo.currentText() == FROZEN_CORE_COUNT
        )
        open_shell = self.multiplicity_spin.value() > 1
        self.ee_singlets_spin.setEnabled(not open_shell)
        self.ee_triplets_spin.setEnabled(not open_shell)
        self.ee_states_spin.setEnabled(open_shell)
        notes = "\n".join(job_notes(self.current_settings()))
        self.job_note.setText(notes)
        self.job_note.setVisible(bool(notes))
        try:
            self.preview_edit.setPlainText(self.build_input())
        except ValueError as exc:
            self._generation_error = str(exc)
            self.preview_edit.setPlainText(f"Cannot generate input:\n{exc}")

    def save_input(self):
        self.follow_molecule()
        if self._generation_error:
            QMessageBox.warning(self, PLUGIN_NAME, self._generation_error)
            return
        default_name = "qchem_job.in"
        if self.filename:
            base = os.path.splitext(os.path.basename(self.filename))[0]
            default_name = f"{base}.in"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Q-Chem Input", default_name, "Q-Chem Input (*.in *.qin)"
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(self.preview_edit.toPlainText())
        except OSError as exc:
            QMessageBox.critical(self, PLUGIN_NAME, str(exc))
            return
        QMessageBox.information(self, PLUGIN_NAME, f"File saved to {path}")
