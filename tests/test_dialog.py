"""Tests for the dialog module's pure helpers (no window is created)."""

import pytest
from rdkit import Chem
from rdkit.Chem import AllChem

from qchem_input_generator.dialog import (
    atoms_from_mol,
    atoms_to_text,
    charge_mult_from_mol,
    parse_atoms_text,
)


def test_parse_atoms_text():
    atoms = parse_atoms_text("O 0.0 0.0 -0.212195\n\nH 1.0 0.0 0.8\n")
    assert atoms == [("O", 0.0, 0.0, -0.212195), ("H", 1.0, 0.0, 0.8)]


def test_parse_atoms_text_bad_line():
    with pytest.raises(ValueError, match="Line 1"):
        parse_atoms_text("O 0.0 0.0\n")


def test_atoms_text_roundtrip():
    atoms = [("O", 0.0, 0.0, -0.212195)]
    assert parse_atoms_text(atoms_to_text(atoms)) == atoms


def _embedded(smiles):
    mol = Chem.MolFromSmiles(smiles)
    mol = Chem.AddHs(mol)
    AllChem.EmbedMolecule(mol, randomSeed=42)
    return mol


def test_atoms_from_mol_reads_symbols_and_conformer():
    mol = _embedded("O")
    atoms = atoms_from_mol(mol)
    assert [a[0] for a in atoms] == ["O", "H", "H"]
    conf = mol.GetConformer()
    for i, (_, x, y, z) in enumerate(atoms):
        pos = conf.GetAtomPosition(i)
        assert (x, y, z) == pytest.approx((pos.x, pos.y, pos.z))


def test_atoms_from_mol_none_and_no_conformer():
    assert atoms_from_mol(None) == []
    assert atoms_from_mol(Chem.MolFromSmiles("O")) == []  # no conformer embedded


def test_charge_mult_from_mol_water_singlet():
    assert charge_mult_from_mol(_embedded("O")) == (0, 1)


def test_charge_mult_from_mol_triplet_oxygen():
    # [O][O] carries one radical electron per oxygen: deriving the
    # multiplicity from parity alone would write it as a singlet.
    mol = Chem.MolFromSmiles("[O][O]")
    assert charge_mult_from_mol(mol) == (0, 3)


def test_charge_mult_from_mol_charged():
    mol = Chem.MolFromSmiles("[NH4+]")
    assert charge_mult_from_mol(mol) == (1, 1)


def test_ghost_atom_is_refused_and_not_counted():
    from qchem_input_generator.generator import QChemSettings, generate_input

    mol = _embedded("O")
    mol.GetAtomWithIdx(1).SetProp("custom_symbol", "H:")
    atoms = atoms_from_mol(mol)
    assert [a[0] for a in atoms] == ["O", "H:", "H"]
    # O and one H have 9 electrons.
    assert charge_mult_from_mol(mol) == (0, 2)
    with pytest.raises(ValueError, match="ghost atom"):
        generate_input(QChemSettings(), atoms)


def test_other_custom_symbols_keep_the_element():
    mol = _embedded("O")
    mol.GetAtomWithIdx(1).SetProp("custom_symbol", "H1")
    assert [a[0] for a in atoms_from_mol(mol)] == ["O", "H", "H"]
