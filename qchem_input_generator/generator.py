"""Pure-Python Q-Chem input file generator (no Qt imports).

Every keyword emitted here was verified against the official Q-Chem
User's Manual; see ``design.md`` in the repository root for the verified
keyword table, sources, and the list of deliberately excluded items.

The public entry point is :func:`generate_input`, which takes a
:class:`QChemSettings` instance and an iterable of atoms, where each atom
is a ``(symbol, x, y, z)`` tuple with Cartesian coordinates in angstrom.
"""

from dataclasses import dataclass, field
import re

__all__ = [
    "BASES",
    "DISPERSIONS",
    "ECPS",
    "JOBTYPES",
    "METHODS",
    "PCM_THEORIES",
    "RIMP2_AUX_BASES",
    "SMD_SOLVENTS",
    "QChemSettings",
    "generate_input",
    "job_notes",
    "settings_from_dict",
    "smd_solvent_keyword",
]

#: Job types for the $rem JOBTYPE variable (manual section 4.3.1;
#: NMR in section 11.13.2). There is no combined OPT+FREQ job type in
#: Q-Chem, and no TDDFT job type; excited states are requested with the
#: CIS_* variables instead.
JOBTYPES = ("SP", "OPT", "FREQ", "FORCE", "TS", "NMR")

#: UI label -> METHOD value, as spelled in the manual (section 5.3.5
#: for the functionals; Chapters 6/7 for the wave-function methods).
#: METHOD is always emitted (never the legacy EXCHANGE variable, which
#: cannot be used for asterisk-marked functionals such as PBE).
#: Q-Chem input is case-insensitive (manual section 3.2); the
#: wave-function spellings below follow the manual's worked examples.
METHODS = {
    "HF": "HF",
    "B3LYP": "B3LYP",
    "BLYP": "BLYP",
    "revPBE": "revPBE",
    "BP86": "BP86",
    "PBE": "PBE",
    "PBE0": "PBE0",
    "TPSS": "TPSS",
    "TPSSh": "TPSSh",
    "SCAN": "SCAN",
    "rSCAN": "rSCAN",
    "r2SCAN": "r2SCAN",
    "M06-L": "M06-L",
    "M06": "M06",
    "M06-2X": "M06-2X",
    "M06-HF": "M06-HF",
    "MN15": "MN15",
    "B97M-V": "B97M-V",
    "B97-D": "B97-D",
    "B97-D3(0)": "B97-D3(0)",
    "CAM-B3LYP": "CAM-B3LYP",
    "wB97": "wB97",
    "wB97X": "wB97X",
    "wB97X-D": "wB97X-D",
    "wB97X-D3": "wB97X-D3",
    "wB97X-V": "wB97X-V",
    "LRC-wPBE": "LRC-wPBE",
    "LC-wPBE08": "LC-wPBE08",
    "MP2": "MP2",
    "RIMP2": "rimp2",
    "CCSD": "CCSD",
    "CCSD(T)": "ccsd(t)",
    "EOM-CCSD": "EOM-CCSD",
    "ADC(2)": "adc(2)",
}

#: Methods with a correlated wave function: frozen core applies to
#: these, and the CIS/TDDFT variables do not.
CORRELATED_METHODS = ("MP2", "RIMP2", "CCSD", "CCSD(T)", "EOM-CCSD", "ADC(2)")

#: Methods that take EE_SINGLETS / EE_TRIPLETS state counts (closed shells)
#: or EE_STATES (open shells).
EE_METHODS = ("EOM-CCSD", "ADC(2)")

#: Functionals that already contain a dispersion correction; combining
#: them with DFT_D would double-count it.
BUILTIN_DISPERSION_METHODS = (
    "wB97X-D", "wB97X-D3", "wB97X-V", "B97M-V", "B97-D", "B97-D3(0)",
)

#: UI label -> BASIS value, as spelled in the manual (Chapter 7/8).
#: Note: the bare strings "6-31G(d)" and "6-31+G(d)" do not appear
#: verbatim in the manual's basis tables (they list "6-31G*" /
#: "6-31+G*" and the "(d,p)" forms), so those labels emit the
#: table-verified star spellings, which denote the identical basis
#: sets (one set of d functions on heavy atoms). See design.md.
#: "GEN" emits BASIS GEN and requires a user-supplied $basis block
#: (``basis_text``); it is the documented partner of ECP GEN.
BASES = {
    "STO-3G": "STO-3G",
    "6-31G(d)": "6-31G*",
    "6-31G(d,p)": "6-31G(d,p)",
    "6-31+G(d)": "6-31+G*",
    "6-311G(d,p)": "6-311G(d,p)",
    "def2-SVP": "def2-SVP",
    "def2-TZVP": "def2-TZVP",
    "cc-pVDZ": "cc-pVDZ",
    "cc-pVTZ": "cc-pVTZ",
    "cc-pVQZ": "cc-pVQZ",
    "aug-cc-pVDZ": "aug-cc-pVDZ",
    "aug-cc-pVTZ": "aug-cc-pVTZ",
    "aug-cc-pVQZ": "aug-cc-pVQZ",
    "LANL2DZ": "LANL2DZ",
    "pcseg-1": "pcseg-1",
    "pcseg-2": "pcseg-2",
    "pcSseg-2": "pcSseg-2",
    "GEN": "GEN",
}

#: UI basis label -> AUX_BASIS value for RI-MP2 (manual section 6.6.5).
#: The verified auxiliary names exist only for these orbital bases.
RIMP2_AUX_BASES = {
    "cc-pVDZ": "rimp2-cc-pvdz",
    "cc-pVTZ": "rimp2-cc-pvtz",
    "aug-cc-pVDZ": "rimp2-aug-cc-pvdz",
    "aug-cc-pVTZ": "rimp2-aug-cc-pvtz",
}

#: UI label -> DFT_D value (manual section 5.7.2, DFT-D).
DISPERSIONS = {
    "None": None,
    "D3": "D3",
    "D3(0)": "D3_ZERO",
    "D3(BJ)": "D3_BJ",
}

#: ECP values for the $rem ECP variable (manual sections 8.3.1-8.3.3).
#: "GEN" emits ECP GEN and requires a user-supplied $ecp block
#: (``ecp_text``) together with BASIS GEN. "auto" emits the ECP that
#: belongs to the basis set, and only when an element needs it (see
#: :func:`matching_ecp`): Q-Chem's own default is no ECP at all.
#: The ECP that goes with BASIS LANL2DZ is called LANL2DZ in the manuals up
#: to 5.0 and fit-LANL2DZ in the manuals from 5.1 on.
ECPS = (
    "auto",
    "none",
    "fit-LANL2DZ",
    "LANL2DZ",
    "HWMB",
    "SBKJC",
    "CRENBS",
    "CRENBL",
    "SRLC",
    "SRSC",
    "LACVP",
    "def2-ecp",
    "GEN",
)

#: Solvent models for SOLVENT_METHOD (manual section 11.2).
SOLVENT_MODELS = ("none", "pcm", "smd")

#: $pcm Theory values (manual section 11.2.4). CPCM is the default;
#: IEFPCM is documented there as a synonym for SSVPE.
PCM_THEORIES = ("CPCM", "IEFPCM")

#: SMD solvent names as printed in the manual's Table 11.7
#: (section 11.2.8.1). The name entered in the $smx section is the
#: table name with spaces and hyphens removed (see smd_solvent_keyword).
#: "trichloromethane" is the table's name for chloroform.
SMD_SOLVENTS = (
    "water",
    "methanol",
    "ethanol",
    "1-propanol",
    "2-propanol",
    "acetone",
    "acetonitrile",
    "benzene",
    "toluene",
    "dichloromethane",
    "trichloromethane",
    "carbon tetrachloride",
    "tetrahydrofuran",
    "diethyl ether",
    "dimethyl sulfoxide",
    "dimethylformamide",
    "hexane",
    "cyclohexane",
    "acetic acid",
    "formic acid",
    "pyridine",
    "aniline",
    "nitromethane",
    "nitrobenzene",
    "fluorobenzene",
    "chlorobenzene",
    "1,4-dioxane",
)

#: POP_MULLIKEN choices: UI label -> emitted value (None = default,
#: emit nothing). "shell" is the manual's integer option 2 (shell
#: populations plus excited-state charges).
POP_MULLIKEN_CHOICES = {
    "default": None,
    "true": "true",
    "false": "false",
    "shell": "2",
}

_ELEMENT_RE = re.compile(r"^[A-Za-z]{1,2}$")

_ELEMENTS = (
    "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co "
    "Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb "
    "Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re "
    "Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu"
).split()

#: Elements whose def2 / LANL2DZ basis holds valence electrons only
#: (manual 5.1 section 8.3 and the ECP guide): def2 from Rb to Rn,
#: LANL2DZ from Na on (H-Ne are all-electron there). The few elements in
#: these ranges that some Q-Chem versions have no ECP for (lanthanides)
#: are kept in: without an ECP their result would be wrong, with one
#: Q-Chem has to find it.
_DEF2_ECP_ELEMENTS = frozenset(_ELEMENTS[_ELEMENTS.index("Rb"):_ELEMENTS.index("Rn") + 1])
_LANL2DZ_ECP_ELEMENTS = frozenset(_ELEMENTS[_ELEMENTS.index("Na"):])


def is_ghost_label(label):
    """True for the XYZ Editor's ghost labels: ``H:``, ``H-Bq``, ``Bq``."""
    label = str(label).strip().upper()
    return label == "BQ" or label.endswith((":", "-BQ"))


def refuse_ghosts(symbols):
    """Raise ValueError when *symbols* has a ghost atom, which is not written."""
    ghosts = [str(symbol) for symbol in symbols if is_ghost_label(symbol)]
    if ghosts:
        raise ValueError(
            f"The molecule has {len(ghosts)} ghost atom(s) ({ghosts[0]}), which this "
            "plugin cannot write. Remove them in the XYZ Editor."
        )


def matching_ecp(basis, symbols):
    """Return (ECP value, elements that need it) for a basis label.

    ``("none", [])`` when no atom of *symbols* needs an ECP with *basis*.
    """
    if basis.startswith("def2-"):
        ecp, covered = "def2-ecp", _DEF2_ECP_ELEMENTS
    elif basis == "LANL2DZ":
        ecp, covered = "fit-LANL2DZ", _LANL2DZ_ECP_ELEMENTS
    else:
        return "none", []
    needed = sorted({str(symbol).capitalize() for symbol in symbols} & covered)
    return (ecp, needed) if needed else ("none", [])


def smd_solvent_keyword(label):
    """Return the $smx solvent keyword for a Table 11.7 name.

    The manual states the name is entered with spaces and hyphens
    removed, e.g. "carbon tetrachloride" -> "carbontetrachloride".
    """
    return label.replace(" ", "").replace("-", "")


@dataclass
class QChemSettings:
    """Settings for one Q-Chem job.

    ``method`` and ``basis`` are UI labels (keys of :data:`METHODS` and
    :data:`BASES`); ``dispersion`` is a UI label of :data:`DISPERSIONS`.
    ``solvent`` is one of ``"none"``, ``"pcm"`` (with a dielectric
    constant and a $pcm Theory) or ``"smd"`` (with an ``smd_solvent``
    name from :data:`SMD_SOLVENTS`).
    """

    jobtype: str = "SP"
    method: str = "B3LYP"
    basis: str = "def2-SVP"
    charge: int = 0
    multiplicity: int = 1
    unrestricted: bool = False
    dispersion: str = "None"
    solvent: str = "none"
    pcm_dielectric: float = 78.39
    pcm_optical_dielectric: float = 1.78  # written with TDDFT in PCM only
    pcm_theory: str = "CPCM"
    smd_solvent: str = "water"
    tddft_nroots: int = 0
    tddft_singlets: bool = True
    tddft_triplets: bool = False
    tddft_rpa: bool = True
    cis_state_deriv: int = 0
    max_scf_cycles: int = 0  # 0 = manual default (50); else MAX_SCF_CYCLES
    scf_convergence: int = 0  # 0 = manual default; else SCF_CONVERGENCE
    thresh: int = 0  # 0 = manual default; else THRESH (integral cutoff 10^-n)
    aux_basis: str = "auto"  # RI-MP2 only: "auto" (verified name) or "none"
    frozen_core_fc: bool = False  # N_FROZEN_CORE fc (freeze all core orbitals)
    frozen_core_count: int = 0  # N_FROZEN_CORE <n> when > 0 (and not fc)
    all_electron: bool = False  # N_FROZEN_CORE 0; Q-Chem >= 5.0 freezes the core itself
    ee_singlets: int = 0  # EE_SINGLETS for EOM-CCSD / ADC(2), closed shell
    ee_triplets: int = 0  # EE_TRIPLETS for EOM-CCSD / ADC(2), closed shell
    ee_states: int = 0  # EE_STATES for EOM-CCSD / ADC(2), open shell
    ecp: str = "auto"  # "auto" = the ECP of the basis, where an element needs it
    ecp_text: str = ""  # $ecp block contents, required when ecp == "GEN"
    basis_text: str = ""  # $basis block contents, required when basis == "GEN"
    pop_mulliken: str = "default"  # key of POP_MULLIKEN_CHOICES
    print_orbitals: int = 0  # PRINT_ORBITALS <n virtuals>; 0 = off
    molden_format: bool = False  # MOLDEN_FORMAT true
    extra_rem: dict = field(default_factory=dict)


def settings_from_dict(data):
    """Build a :class:`QChemSettings` from a plain dict (unknown keys rejected)."""
    known = {f.name for f in QChemSettings.__dataclass_fields__.values()}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"Unknown Q-Chem setting(s): {sorted(unknown)}")
    return QChemSettings(**data)


def job_notes(settings):
    """Return remarks on a valid input that the user should read."""
    notes = []
    if settings.jobtype == "TS" and not any(
        str(key).upper() == "GEOM_OPT_HESSIAN" for key in settings.extra_rem
    ):
        notes.append(
            "Transition state search: this input reads no Hessian, and many Q-Chem "
            "versions then start from an approximate one and can miss the saddle "
            "point. Run a FREQ job on this structure first and add GEOM_OPT_HESSIAN "
            "READ to the TS job."
        )
    return notes


def _check_electron_count(settings, atoms):
    """Refuse a multiplicity that the number of electrons does not allow."""
    try:
        nuclear = sum(_ELEMENTS.index(atom[0].capitalize()) + 1 for atom in atoms)
    except ValueError:  # an element that is not in the table
        return
    electrons = nuclear - settings.charge
    unpaired = settings.multiplicity - 1
    if electrons < 0:
        raise ValueError(f"charge {settings.charge} removes more electrons than there are")
    if unpaired > electrons or (electrons - unpaired) % 2:
        raise ValueError(
            f"multiplicity {settings.multiplicity} is not possible with {electrons} "
            f"electrons (charge {settings.charge})"
        )


def _validate(settings, atoms):
    if settings.jobtype not in JOBTYPES:
        raise ValueError(f"jobtype must be one of {JOBTYPES}, got {settings.jobtype!r}")
    if settings.method not in METHODS:
        raise ValueError(f"method must be one of {sorted(METHODS)}, got {settings.method!r}")
    if settings.basis not in BASES:
        raise ValueError(f"basis must be one of {sorted(BASES)}, got {settings.basis!r}")
    if settings.dispersion not in DISPERSIONS:
        raise ValueError(
            f"dispersion must be one of {sorted(DISPERSIONS)}, got {settings.dispersion!r}"
        )
    if settings.solvent not in SOLVENT_MODELS:
        raise ValueError(f"solvent must be one of {SOLVENT_MODELS}, got {settings.solvent!r}")
    if not isinstance(settings.charge, int):
        raise ValueError("charge must be an integer")
    if not isinstance(settings.multiplicity, int) or settings.multiplicity < 1:
        raise ValueError("multiplicity must be a positive integer")
    if settings.dispersion != "None" and settings.method in BUILTIN_DISPERSION_METHODS:
        raise ValueError(
            f"{settings.method} already includes its built-in dispersion correction; "
            "do not combine it with DFT_D"
        )
    if settings.dispersion != "None" and settings.method in ("HF",) + CORRELATED_METHODS:
        raise ValueError("DFT_D dispersion applies to DFT methods only")
    if settings.solvent == "pcm" and not settings.pcm_dielectric > 0:
        raise ValueError("pcm_dielectric must be positive")
    if settings.solvent == "pcm" and not settings.pcm_optical_dielectric >= 1:
        raise ValueError("pcm_optical_dielectric must be at least 1")
    if settings.pcm_theory not in PCM_THEORIES:
        raise ValueError(
            f"pcm_theory must be one of {PCM_THEORIES}, got {settings.pcm_theory!r}"
        )
    if settings.smd_solvent not in SMD_SOLVENTS:
        raise ValueError(
            f"smd_solvent must be one of {SMD_SOLVENTS}, got {settings.smd_solvent!r}"
        )
    if settings.tddft_nroots < 0:
        raise ValueError("tddft_nroots must be >= 0")
    if settings.tddft_nroots > 0 and settings.method in CORRELATED_METHODS:
        raise ValueError(
            f"TDDFT (CIS_N_ROOTS) requires an SCF method, not {settings.method}"
        )
    if settings.cis_state_deriv < 0:
        raise ValueError("cis_state_deriv must be >= 0")
    if settings.cis_state_deriv > settings.tddft_nroots:
        raise ValueError("cis_state_deriv cannot exceed tddft_nroots")
    for name in ("max_scf_cycles", "scf_convergence", "thresh"):
        if getattr(settings, name) < 0:
            raise ValueError(f"{name} must be >= 0")
    if settings.aux_basis not in ("auto", "none"):
        raise ValueError(f"aux_basis must be 'auto' or 'none', got {settings.aux_basis!r}")
    if settings.aux_basis == "auto" and settings.method == "RIMP2":
        if settings.basis not in RIMP2_AUX_BASES:
            raise ValueError(
                f"no verified rimp2 auxiliary basis for basis {settings.basis!r}; "
                f"verified pairs: {sorted(RIMP2_AUX_BASES)} (or set aux_basis='none')"
            )
    if (
        settings.frozen_core_fc or settings.frozen_core_count > 0 or settings.all_electron
    ) and (
        settings.method not in CORRELATED_METHODS
    ):
        raise ValueError("frozen core (N_FROZEN_CORE) requires a correlated method")
    if settings.frozen_core_count < 0:
        raise ValueError("frozen_core_count must be >= 0")
    if settings.all_electron and (settings.frozen_core_fc or settings.frozen_core_count > 0):
        raise ValueError("all_electron and a frozen core exclude each other")
    if min(settings.ee_singlets, settings.ee_triplets, settings.ee_states) < 0:
        raise ValueError("ee_singlets / ee_triplets / ee_states must be >= 0")
    closed_shell_states = settings.ee_singlets > 0 or settings.ee_triplets > 0
    if (closed_shell_states or settings.ee_states > 0) and (
        settings.method not in EE_METHODS
    ):
        raise ValueError("EE_SINGLETS / EE_TRIPLETS / EE_STATES require EOM-CCSD or ADC(2)")
    if settings.method in EE_METHODS and settings.multiplicity > 1:
        if closed_shell_states:
            raise ValueError(
                "ee_singlets / ee_triplets (EE_SINGLETS / EE_TRIPLETS) are valid only for "
                "closed shells: give the number of states as ee_states (EE_STATES)"
            )
        if settings.ee_states == 0:
            raise ValueError(f"{settings.method} for an open shell needs ee_states > 0")
    elif settings.method in EE_METHODS:
        if settings.ee_states > 0:
            raise ValueError(
                "ee_states is for open shells: use ee_singlets / ee_triplets instead"
            )
        if not closed_shell_states:
            raise ValueError(
                f"{settings.method} needs at least one of ee_singlets / ee_triplets > 0"
            )
    if settings.ecp not in ECPS:
        raise ValueError(f"ecp must be one of {ECPS}, got {settings.ecp!r}")
    if settings.ecp == "GEN" and not settings.ecp_text.strip():
        raise ValueError("ecp GEN requires the $ecp block contents (ecp_text)")
    if settings.ecp == "GEN" and settings.basis != "GEN":
        raise ValueError("ecp GEN requires basis GEN (with a $basis block)")
    if settings.basis == "GEN" and not settings.basis_text.strip():
        raise ValueError("basis GEN requires the $basis block contents (basis_text)")
    if settings.pop_mulliken not in POP_MULLIKEN_CHOICES:
        raise ValueError(
            f"pop_mulliken must be one of {sorted(POP_MULLIKEN_CHOICES)}, "
            f"got {settings.pop_mulliken!r}"
        )
    if settings.print_orbitals < 0:
        raise ValueError("print_orbitals must be >= 0")
    if not atoms:
        raise ValueError("at least one atom is required")
    for atom in atoms:
        symbol = atom[0]
        refuse_ghosts([symbol])
        if not _ELEMENT_RE.match(str(symbol)):
            raise ValueError(f"invalid element symbol: {symbol!r}")
    _check_electron_count(settings, atoms)
    if settings.ecp == "none" and not _has_extra_ecp(settings):
        ecp, needed = matching_ecp(settings.basis, [atom[0] for atom in atoms])
        if needed:
            raise ValueError(
                f"{settings.basis} needs an ECP for {', '.join(needed)}: "
                f"set ECP to auto or {ecp}"
            )


def _has_extra_ecp(settings):
    return any(str(key).upper() == "ECP" for key in settings.extra_rem)


def _format_bool(value):
    return "true" if value else "false"


def generate_input(settings, atoms):
    """Return the complete Q-Chem input text for *settings* and *atoms*.

    *atoms* is an iterable of ``(symbol, x, y, z)`` tuples, coordinates
    in angstrom (the manual's default for $molecule).
    """
    atoms = [(str(sym), float(x), float(y), float(z)) for sym, x, y, z in atoms]
    _validate(settings, atoms)

    lines = ["$molecule", f"{settings.charge} {settings.multiplicity}"]
    for symbol, x, y, z in atoms:
        lines.append(f"{symbol.capitalize()} {x:.6f} {y:.6f} {z:.6f}")
    lines.append("$end")
    lines.append("")

    rem = [
        ("JOBTYPE", settings.jobtype),
        ("METHOD", METHODS[settings.method]),
        ("BASIS", BASES[settings.basis]),
    ]
    if settings.method == "RIMP2" and settings.aux_basis == "auto":
        rem.append(("AUX_BASIS", RIMP2_AUX_BASES[settings.basis]))
    ecp = settings.ecp
    if ecp == "auto":
        ecp = "none"
        if not _has_extra_ecp(settings):
            ecp, _ = matching_ecp(settings.basis, [atom[0] for atom in atoms])
    if ecp != "none":
        rem.append(("ECP", ecp))
    if settings.frozen_core_fc:
        rem.append(("N_FROZEN_CORE", "fc"))
    elif settings.frozen_core_count > 0:
        rem.append(("N_FROZEN_CORE", str(settings.frozen_core_count)))
    elif settings.all_electron:
        rem.append(("N_FROZEN_CORE", "0"))
    if settings.unrestricted:
        rem.append(("UNRESTRICTED", "true"))
    dft_d = DISPERSIONS[settings.dispersion]
    if dft_d is not None:
        rem.append(("DFT_D", dft_d))
    if settings.max_scf_cycles > 0:
        rem.append(("MAX_SCF_CYCLES", str(settings.max_scf_cycles)))
    if settings.scf_convergence > 0:
        rem.append(("SCF_CONVERGENCE", str(settings.scf_convergence)))
    if settings.thresh > 0:
        rem.append(("THRESH", str(settings.thresh)))
    if settings.solvent != "none":
        rem.append(("SOLVENT_METHOD", settings.solvent))
    if settings.tddft_nroots > 0:
        rem.append(("CIS_N_ROOTS", str(settings.tddft_nroots)))
        rem.append(("CIS_SINGLETS", _format_bool(settings.tddft_singlets)))
        rem.append(("CIS_TRIPLETS", _format_bool(settings.tddft_triplets)))
        if settings.tddft_rpa:
            rem.append(("RPA", "true"))
        if settings.cis_state_deriv > 0:
            rem.append(("CIS_STATE_DERIV", str(settings.cis_state_deriv)))
    if settings.ee_singlets > 0:
        rem.append(("EE_SINGLETS", str(settings.ee_singlets)))
    if settings.ee_triplets > 0:
        rem.append(("EE_TRIPLETS", str(settings.ee_triplets)))
    if settings.ee_states > 0:
        rem.append(("EE_STATES", str(settings.ee_states)))
    pop_mulliken = POP_MULLIKEN_CHOICES[settings.pop_mulliken]
    if pop_mulliken is not None:
        rem.append(("POP_MULLIKEN", pop_mulliken))
    if settings.print_orbitals > 0:
        rem.append(("PRINT_ORBITALS", str(settings.print_orbitals)))
    if settings.molden_format:
        rem.append(("MOLDEN_FORMAT", "true"))
    for key, value in settings.extra_rem.items():
        rem.append((str(key).upper(), str(value)))

    lines.append("$rem")
    lines.extend(f"   {key} {value}" for key, value in rem)
    lines.append("$end")

    if settings.basis == "GEN":
        lines += ["", "$basis", settings.basis_text.strip("\n"), "$end"]
    if settings.ecp == "GEN":
        lines += ["", "$ecp", settings.ecp_text.strip("\n"), "$end"]

    if settings.solvent == "pcm":
        dielectric = f"{settings.pcm_dielectric:g}"
        lines += [
            "",
            "$pcm",
            f"   Theory {settings.pcm_theory}",
            "   Method SWIG",
            "   Solver Inversion",
            "$end",
            "",
            "$solvent",
            f"   Dielectric {dielectric}",
        ]
        if settings.tddft_nroots > 0:
            lines.append(f"   OpticalDielectric {settings.pcm_optical_dielectric:g}")
        lines.append("$end")
    elif settings.solvent == "smd":
        lines += ["", "$smx", f"   solvent {smd_solvent_keyword(settings.smd_solvent)}", "$end"]

    return "\n".join(lines) + "\n"
