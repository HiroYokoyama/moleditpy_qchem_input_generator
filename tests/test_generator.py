"""Tests for the pure-Python Q-Chem input generator."""

import pytest

from qchem_input_generator.generator import (
    QChemSettings,
    generate_input,
    job_notes,
    settings_from_dict,
)

WATER = [
    ("O", 0.0, 0.0, -0.212195),
    ("H", 1.370265, 0.0, 0.848778),
    ("H", -1.370265, 0.0, 0.848778),
]

METHYL = [  # CH3 radical, doublet
    ("C", 0.0, 0.0, 0.0),
    ("H", 1.079, 0.0, 0.0),
    ("H", -0.360, 1.019, 0.0),
    ("H", -0.360, -0.510, 0.883),
]


def test_sp_golden():
    text = generate_input(QChemSettings(), WATER)
    assert text == (
        "$molecule\n"
        "0 1\n"
        "O 0.000000 0.000000 -0.212195\n"
        "H 1.370265 0.000000 0.848778\n"
        "H -1.370265 0.000000 0.848778\n"
        "$end\n"
        "\n"
        "$rem\n"
        "   JOBTYPE SP\n"
        "   METHOD B3LYP\n"
        "   BASIS def2-SVP\n"
        "$end\n"
    )


def test_opt_golden():
    settings = QChemSettings(jobtype="OPT", method="PBE0", basis="cc-pVTZ")
    text = generate_input(settings, WATER)
    assert text == (
        "$molecule\n"
        "0 1\n"
        "O 0.000000 0.000000 -0.212195\n"
        "H 1.370265 0.000000 0.848778\n"
        "H -1.370265 0.000000 0.848778\n"
        "$end\n"
        "\n"
        "$rem\n"
        "   JOBTYPE OPT\n"
        "   METHOD PBE0\n"
        "   BASIS cc-pVTZ\n"
        "$end\n"
    )


def test_freq_jobtype():
    text = generate_input(QChemSettings(jobtype="FREQ"), WATER)
    assert "   JOBTYPE FREQ\n" in text


def test_open_shell_unrestricted():
    settings = QChemSettings(multiplicity=2, unrestricted=True)
    text = generate_input(settings, METHYL)
    assert text.splitlines()[1] == "0 2"
    assert "   UNRESTRICTED true\n" in text


def test_closed_shell_has_no_unrestricted():
    text = generate_input(QChemSettings(), WATER)
    assert "UNRESTRICTED" not in text


def test_mp2_method():
    text = generate_input(QChemSettings(method="MP2"), WATER)
    assert "   METHOD MP2\n" in text


def test_wb97xd_spelling():
    text = generate_input(QChemSettings(method="wB97X-D"), WATER)
    assert "   METHOD wB97X-D\n" in text


def test_631gd_label_emits_verified_star_spelling():
    # "6-31G(d)" is not a verbatim BASIS string in the manual tables;
    # the verified spelling for the same set is "6-31G*". See design.md.
    text = generate_input(QChemSettings(basis="6-31G(d)"), WATER)
    assert "   BASIS 6-31G*\n" in text


def test_dispersion_d3bj():
    text = generate_input(QChemSettings(dispersion="D3(BJ)"), WATER)
    assert "   DFT_D D3_BJ\n" in text


def test_wb97xd_with_dispersion_rejected():
    settings = QChemSettings(method="wB97X-D", dispersion="D3(BJ)")
    with pytest.raises(ValueError, match="dispersion"):
        generate_input(settings, WATER)


def test_pcm_solvent_golden():
    text = generate_input(QChemSettings(solvent="pcm"), WATER)
    assert "   SOLVENT_METHOD pcm\n" in text
    assert text.endswith(
        "$pcm\n"
        "   Theory CPCM\n"
        "   Method SWIG\n"
        "   Solver Inversion\n"
        "$end\n"
        "\n"
        "$solvent\n"
        "   Dielectric 78.39\n"
        "$end\n"
    )


def test_smd_solvent_golden():
    text = generate_input(QChemSettings(solvent="smd"), WATER)
    assert "   SOLVENT_METHOD smd\n" in text
    assert text.endswith("$smx\n   solvent water\n$end\n")


def test_tddft_block():
    settings = QChemSettings(tddft_nroots=5, tddft_triplets=True)
    text = generate_input(settings, WATER)
    assert "   CIS_N_ROOTS 5\n" in text
    assert "   CIS_SINGLETS true\n" in text
    assert "   CIS_TRIPLETS true\n" in text
    assert "   RPA true\n" in text
    # There is no TDDFT job type in Q-Chem.
    assert "JOBTYPE TDDFT" not in text


def test_tddft_tda_omits_rpa():
    settings = QChemSettings(tddft_nroots=3, tddft_rpa=False)
    text = generate_input(settings, WATER)
    assert "   CIS_N_ROOTS 3\n" in text
    assert "RPA" not in text


def test_tddft_with_mp2_rejected():
    settings = QChemSettings(method="MP2", tddft_nroots=5)
    with pytest.raises(ValueError, match="MP2"):
        generate_input(settings, WATER)


def test_no_atoms_rejected():
    with pytest.raises(ValueError, match="at least one atom"):
        generate_input(QChemSettings(), [])


def test_unknown_method_rejected():
    with pytest.raises(ValueError, match="method"):
        generate_input(QChemSettings(method="B3LYP-D4"), WATER)


def test_ts_and_nmr_jobtypes():
    for jobtype in ("TS", "NMR"):
        text = generate_input(QChemSettings(jobtype=jobtype), WATER)
        assert f"   JOBTYPE {jobtype}\n" in text


@pytest.mark.parametrize(
    "label,emitted",
    [
        ("BLYP", "BLYP"),
        ("revPBE", "revPBE"),
        ("BP86", "BP86"),
        ("TPSS", "TPSS"),
        ("SCAN", "SCAN"),
        ("r2SCAN", "r2SCAN"),
        ("M06-L", "M06-L"),
        ("B97M-V", "B97M-V"),
        ("M06-HF", "M06-HF"),
        ("MN15", "MN15"),
        ("CAM-B3LYP", "CAM-B3LYP"),
        ("wB97X-V", "wB97X-V"),
        ("wB97X-D3", "wB97X-D3"),
        ("LRC-wPBE", "LRC-wPBE"),
        ("LC-wPBE08", "LC-wPBE08"),
        ("B97-D", "B97-D"),
        ("CCSD", "CCSD"),
        ("CCSD(T)", "ccsd(t)"),
        ("ADC(2)", "adc(2)"),
    ],
)
def test_expanded_methods_spelling(label, emitted):
    extra = {}
    if label == "ADC(2)":
        extra = {"ee_singlets": 3}
    text = generate_input(QChemSettings(method=label, **extra), WATER)
    assert f"   METHOD {emitted}\n" in text


def test_plain_lc_wpbe_not_offered():
    # The manual's functional list has LC-wPBE08 / LRC-wPBE only.
    with pytest.raises(ValueError, match="method"):
        generate_input(QChemSettings(method="LC-wPBE"), WATER)


@pytest.mark.parametrize(
    "label,emitted",
    [
        ("6-31+G(d)", "6-31+G*"),
        ("cc-pVQZ", "cc-pVQZ"),
        ("aug-cc-pVDZ", "aug-cc-pVDZ"),
        ("aug-cc-pVTZ", "aug-cc-pVTZ"),
        ("aug-cc-pVQZ", "aug-cc-pVQZ"),
        ("LANL2DZ", "LANL2DZ"),
        ("pcseg-1", "pcseg-1"),
        ("pcseg-2", "pcseg-2"),
        ("pcSseg-2", "pcSseg-2"),
    ],
)
def test_expanded_bases_spelling(label, emitted):
    text = generate_input(QChemSettings(basis=label), WATER)
    assert f"   BASIS {emitted}\n" in text


def test_unverified_bases_not_offered():
    for label in ("def2-TZVPP", "def2-QZVP", "6-311++G(d,p)", "pc-1"):
        with pytest.raises(ValueError, match="basis"):
            generate_input(QChemSettings(basis=label), WATER)


def test_scf_controls():
    settings = QChemSettings(max_scf_cycles=200, scf_convergence=8, thresh=14)
    text = generate_input(settings, WATER)
    assert "   MAX_SCF_CYCLES 200\n" in text
    assert "   SCF_CONVERGENCE 8\n" in text
    assert "   THRESH 14\n" in text


def test_scf_controls_off_by_default():
    text = generate_input(QChemSettings(), WATER)
    assert "MAX_SCF_CYCLES" not in text
    assert "SCF_CONVERGENCE" not in text
    assert "THRESH" not in text


def test_rimp2_with_aux_basis_golden():
    settings = QChemSettings(method="RIMP2", basis="cc-pVTZ")
    text = generate_input(settings, WATER)
    assert "   METHOD rimp2\n" in text
    assert "   AUX_BASIS rimp2-cc-pvtz\n" in text


def test_rimp2_without_verified_aux_pair_rejected():
    settings = QChemSettings(method="RIMP2", basis="def2-SVP")
    with pytest.raises(ValueError, match="auxiliary basis"):
        generate_input(settings, WATER)


def test_rimp2_aux_none_allowed():
    settings = QChemSettings(method="RIMP2", basis="def2-SVP", aux_basis="none")
    text = generate_input(settings, WATER)
    assert "AUX_BASIS" not in text


def test_frozen_core_fc_and_count():
    text = generate_input(QChemSettings(method="MP2", frozen_core_fc=True), WATER)
    assert "   N_FROZEN_CORE fc\n" in text
    text = generate_input(QChemSettings(method="CCSD", frozen_core_count=2), WATER)
    assert "   N_FROZEN_CORE 2\n" in text


def test_all_electron_correlation_is_written():
    # Q-Chem 5.0 and later freeze the core when N_FROZEN_CORE is missing.
    text = generate_input(QChemSettings(method="MP2", all_electron=True), WATER)
    assert "   N_FROZEN_CORE 0\n" in text
    assert "N_FROZEN_CORE" not in generate_input(QChemSettings(method="MP2"), WATER)
    for extra in ({"frozen_core_fc": True}, {"frozen_core_count": 1}):
        with pytest.raises(ValueError, match="exclude each other"):
            generate_input(QChemSettings(method="MP2", all_electron=True, **extra), WATER)


def test_frozen_core_rejected_for_dft():
    for extra in ({"frozen_core_fc": True}, {"all_electron": True}):
        with pytest.raises(ValueError, match="frozen core"):
            generate_input(QChemSettings(method="B3LYP", **extra), WATER)


def test_eom_ccsd_ee_block():
    settings = QChemSettings(method="EOM-CCSD", ee_singlets=3, ee_triplets=2)
    text = generate_input(settings, WATER)
    assert "   METHOD EOM-CCSD\n" in text
    assert "   EE_SINGLETS 3\n" in text
    assert "   EE_TRIPLETS 2\n" in text


def test_eom_ccsd_requires_states():
    with pytest.raises(ValueError, match="ee_singlets"):
        generate_input(QChemSettings(method="EOM-CCSD"), WATER)


@pytest.mark.parametrize("method", ["EOM-CCSD", "ADC(2)"])
def test_open_shell_states_use_ee_states(method):
    text = generate_input(
        QChemSettings(method=method, multiplicity=2, ee_states=4), METHYL
    )
    assert "   EE_STATES 4\n" in text
    assert "EE_SINGLETS" not in text and "EE_TRIPLETS" not in text
    with pytest.raises(ValueError, match="only for closed shells"):
        generate_input(QChemSettings(method=method, multiplicity=2, ee_singlets=4), METHYL)
    with pytest.raises(ValueError, match="needs ee_states"):
        generate_input(QChemSettings(method=method, multiplicity=2), METHYL)
    with pytest.raises(ValueError, match="is for open shells"):
        generate_input(QChemSettings(method=method, ee_states=4), WATER)


def test_ee_rejected_for_plain_ccsd():
    with pytest.raises(ValueError, match="EE_SINGLETS"):
        generate_input(QChemSettings(method="CCSD", ee_singlets=1), WATER)


def test_ecp_builtin():
    settings = QChemSettings(basis="LANL2DZ", ecp="LANL2DZ")
    text = generate_input(settings, WATER)
    assert "   ECP LANL2DZ\n" in text
    text = generate_input(QChemSettings(basis="def2-TZVP", ecp="def2-ecp"), WATER)
    assert "   ECP def2-ecp\n" in text


HI = [("H", 0.0, 0.0, 0.0), ("I", 0.0, 0.0, 1.609)]
HCL = [("H", 0.0, 0.0, 0.0), ("Cl", 0.0, 0.0, 1.275)]


@pytest.mark.parametrize(
    "basis,atoms,ecp",
    [
        ("def2-SVP", HI, "def2-ecp"),
        ("def2-TZVP", [("pd", 0.0, 0.0, 0.0)], "def2-ecp"),
        ("def2-SVP", [("Rb", 0.0, 0.0, 0.0)], "def2-ecp"),
        ("def2-SVP", [("Rn", 0.0, 0.0, 0.0)], "def2-ecp"),
        ("def2-SVP", [("Kr", 0.0, 0.0, 0.0)], None),
        ("def2-SVP", HCL, None),
        ("LANL2DZ", HI, "fit-LANL2DZ"),
        ("LANL2DZ", HCL, "fit-LANL2DZ"),
        ("LANL2DZ", [("Na", 0.0, 0.0, 0.0)], "fit-LANL2DZ"),
        ("LANL2DZ", WATER, None),
        ("cc-pVDZ", HCL, None),
        ("STO-3G", HI, None),
    ],
)
def test_ecp_follows_the_basis(basis, atoms, ecp):
    odd = atoms[0][0] in ("Rb", "Na")
    text = generate_input(QChemSettings(basis=basis, multiplicity=2 if odd else 1), atoms)
    lines = [line for line in text.splitlines() if line.split()[:1] == ["ECP"]]
    assert lines == ([f"   ECP {ecp}"] if ecp else [])


def test_ecp_none_refused_where_the_basis_needs_one():
    with pytest.raises(ValueError, match="needs an ECP for I: set ECP to auto or def2-ecp"):
        generate_input(QChemSettings(ecp="none"), HI)
    assert "ECP" not in generate_input(QChemSettings(ecp="none"), WATER)


def test_chosen_ecp_is_not_replaced():
    # Q-Chem 5.0 and older know the LANL2DZ ECP only without "fit-".
    text = generate_input(QChemSettings(basis="LANL2DZ", ecp="LANL2DZ"), HI)
    assert "   ECP LANL2DZ\n" in text and "fit-" not in text
    text = generate_input(QChemSettings(basis="def2-SVP", ecp="SRSC"), HI)
    assert "   ECP SRSC\n" in text and "def2-ecp" not in text
    for ecp in ("auto", "none"):
        text = generate_input(
            QChemSettings(ecp=ecp, extra_rem={"ecp": "def2-ecp"}), HI
        )
        assert text.count("ECP ") == 1


def test_ecp_gen_blocks_golden():
    settings = QChemSettings(
        basis="GEN",
        basis_text="Zn 0\nLANL2DZ\n****",
        ecp="GEN",
        ecp_text="Zn 0\nLANL2DZ\n2 1\nf potential\n2 1.0 0.0",
    )
    text = generate_input(settings, WATER)
    assert "   BASIS GEN\n" in text
    assert "   ECP GEN\n" in text
    assert "$basis\nZn 0\nLANL2DZ\n****\n$end\n" in text
    assert "$ecp\nZn 0\nLANL2DZ\n" in text


def test_ecp_gen_requires_blocks_and_gen_basis():
    with pytest.raises(ValueError, match="ecp_text"):
        generate_input(QChemSettings(basis="GEN", basis_text="x", ecp="GEN"), WATER)
    with pytest.raises(ValueError, match="basis GEN"):
        generate_input(
            QChemSettings(basis="def2-SVP", ecp="GEN", ecp_text="x"), WATER
        )
    with pytest.raises(ValueError, match="basis_text"):
        generate_input(QChemSettings(basis="GEN"), WATER)


def test_pcm_iefpcm_theory():
    text = generate_input(QChemSettings(solvent="pcm", pcm_theory="IEFPCM"), WATER)
    assert "   Theory IEFPCM\n" in text


def test_optical_dielectric_is_written_with_tddft_in_pcm():
    settings = QChemSettings(
        solvent="pcm", pcm_dielectric=2.38, pcm_optical_dielectric=2.24, tddft_nroots=3
    )
    text = generate_input(settings, WATER)
    assert text.endswith(
        "$solvent\n   Dielectric 2.38\n   OpticalDielectric 2.24\n$end\n"
    )
    settings.tddft_nroots = 0
    assert "OpticalDielectric" not in generate_input(settings, WATER)
    settings.pcm_optical_dielectric = 0.5
    with pytest.raises(ValueError, match="pcm_optical_dielectric"):
        generate_input(settings, WATER)


def test_ts_search_without_a_hessian_has_a_note():
    assert "GEOM_OPT_HESSIAN" in job_notes(QChemSettings(jobtype="TS"))[0]
    assert job_notes(QChemSettings(jobtype="OPT")) == []
    with_hessian = QChemSettings(jobtype="TS", extra_rem={"geom_opt_hessian": "READ"})
    assert job_notes(with_hessian) == []


@pytest.mark.parametrize("charge,multiplicity", [(0, 2), (1, 1), (0, 12), (11, 1)])
def test_impossible_charge_and_multiplicity_refused(charge, multiplicity):
    with pytest.raises(ValueError, match="electrons"):
        generate_input(QChemSettings(charge=charge, multiplicity=multiplicity), WATER)
    generate_input(QChemSettings(charge=1, multiplicity=2), WATER)
    generate_input(QChemSettings(charge=0, multiplicity=3), WATER)


def test_smd_solvent_names():
    settings = QChemSettings(solvent="smd", smd_solvent="dimethyl sulfoxide")
    text = generate_input(settings, WATER)
    assert text.endswith("$smx\n   solvent dimethylsulfoxide\n$end\n")
    settings = QChemSettings(solvent="smd", smd_solvent="carbon tetrachloride")
    text = generate_input(settings, WATER)
    assert "   solvent carbontetrachloride\n" in text


def test_smd_solvent_keyword_rule():
    from qchem_input_generator.generator import smd_solvent_keyword

    assert smd_solvent_keyword("1,4-dioxane") == "1,4dioxane"
    assert smd_solvent_keyword("water") == "water"


def test_population_options():
    text = generate_input(QChemSettings(pop_mulliken="shell"), WATER)
    assert "   POP_MULLIKEN 2\n" in text
    text = generate_input(QChemSettings(pop_mulliken="false"), WATER)
    assert "   POP_MULLIKEN false\n" in text
    settings = QChemSettings(print_orbitals=10, molden_format=True)
    text = generate_input(settings, WATER)
    assert "   PRINT_ORBITALS 10\n" in text
    assert "   MOLDEN_FORMAT true\n" in text


def test_population_off_by_default():
    text = generate_input(QChemSettings(), WATER)
    assert "POP_MULLIKEN" not in text
    assert "PRINT_ORBITALS" not in text
    assert "MOLDEN_FORMAT" not in text


def test_builtin_dispersion_functionals_reject_dft_d():
    for method in ("wB97X-D3", "B97-D", "wB97X-V", "B97M-V"):
        with pytest.raises(ValueError, match="dispersion"):
            generate_input(QChemSettings(method=method, dispersion="D3"), WATER)


def test_settings_from_dict_roundtrip():
    settings = settings_from_dict({"jobtype": "OPT", "charge": -1})
    assert settings.jobtype == "OPT"
    assert settings.charge == -1
    with pytest.raises(ValueError, match="Unknown"):
        settings_from_dict({"jobtyp": "OPT"})
