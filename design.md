# Q-Chem Input Generator — design and manual verification

Version 0.1.0, famous-only scope. Every keyword emitted by
`qchem_input_generator/generator.py` was verified against the official
Q-Chem User's Manual (`manual.q-chem.com`). Q-Chem input is
case-insensitive (manual 5.0, §3.2), so the case shown is the manual's
own. Nothing was tested against a real Q-Chem executable — Q-Chem is
commercial and no licence is available in the development environment.

Full research notes: `~/workspace/qchem-turbomole-generators/design/qchem_manual_scope.md`
(prepared 2026-11-28); the tables below are the shipped subset.

## Verified keyword table

### File structure

| Item | Spelling / format | Source |
|---|---|---|
| Sections | `$name` … `$end`; one `$rem` variable per line | §3.2, Q-Chem 5.0 — https://manual.q-chem.com/5.0/sect-rem.html |
| Minimum job | `METHOD` + `BASIS` always required; `JOBTYPE` defaults to `SP` | Same page |

### $molecule

| Item | Format | Source |
|---|---|---|
| First line | Net charge, spin multiplicity (e.g. `0 1`) | §3.3.2, Q-Chem 6.2 — https://manual.q-chem.com/6.2/sect_molinput_coords.html |
| Atom lines | `symbol x y z`, Cartesian, angstrom by default | Same page, §3.3.2.1 |

### $rem variables

| Keyword | Values shipped | Source |
|---|---|---|
| `JOBTYPE` | `SP`, `OPT`, `FREQ`, `FORCE`, `TS`, `NMR` | §4.3.1, Q-Chem 4.4 — https://manual.q-chem.com/4.4/sec-SCF_job-control.html ; `NMR` (GIAO shifts) §11.13.2, Q-Chem 5.2 / §10.12.1, Q-Chem 4.4 |
| `METHOD` | see method table below | §5.3.5, Q-Chem 6.2 — https://manual.q-chem.com/6.2/sect_DFTexchangecorrelation.html ; Chapters 6/7 for wave-function methods |
| `BASIS` | see basis table below | Chapters 7/8 (below) |
| `UNRESTRICTED` | `true` for open-shell (LOGICAL, default FALSE = closed shell) | §4.3.1, Q-Chem 5.1 — https://manual.q-chem.com/5.1/sect-gen_scfman.html |
| `DFT_D` | `D3` (recommended), `D3_ZERO` = D3(0), `D3_BJ` = D3(BJ) | §5.7.2, Q-Chem 5.3 — https://manual.q-chem.com/5.3/subsec_DFT-D.html |
| `MAX_SCF_CYCLES` | integer (manual default 50); emitted only when set | §4.5.2, Q-Chem 5.1 (SCF controls) |
| `SCF_CONVERGENCE` | integer (defaults 5 SP / 7 opt+freq); emitted only when set | Same |
| `THRESH` | integer, integral/screening cutoff 10^−n; emitted only when set | Same; used throughout the manual's examples (guidance: THRESH ≥ SCF_CONVERGENCE + 3) |
| `AUX_BASIS` | `rimp2-cc-pvdz`, `rimp2-cc-pvtz`, `rimp2-aug-cc-pvdz`, `rimp2-aug-cc-pvtz` (auto-paired with the orbital basis) | §6.6.5, Q-Chem 6.2 |
| `N_FROZEN_CORE` | `fc` (freeze all core), `0` (all electrons) or an integer count; nothing with "Q-Chem default", which freezes the core since Q-Chem 5.0 | §6.6.4, Q-Chem 5.3; §6.2, Q-Chem 5.2 (default); Examples 6.7/6.10 (also CCSD(T) examples §6.9.5) |
| `EE_SINGLETS` / `EE_TRIPLETS` | integer state counts for EOM-CCSD / ADC(2) | §7.8.15, Q-Chem 5.2 (EOM-CCSD); §7.11.9, Q-Chem 5.3 (ADC(2)). "Valid only for closed-shell references" (§7.10.17, Q-Chem 6.0) |
| `EE_STATES` | integer state count for EOM-CCSD / ADC(2) with multiplicity > 1 | §7.10.17, Q-Chem 6.0; §7.11.12, Q-Chem 6.3 (ADC) |
| `ECP` | `fit-LANL2DZ`, `LANL2DZ`, `HWMB`, `SBKJC`, `CRENBS`, `CRENBL`, `SRLC`, `SRSC`, `LACVP`, `def2-ecp`, `GEN` | §8.3.1–8.3.3, Q-Chem 5.0; §8.10.5, Q-Chem 6.2 (`def2-ecp` example with `BASIS def2-sv(p)`). §8.12, Q-Chem 5.3 (Example 8.6) pairs `ECP fit-lanl2dz` with `BASIS lanl2dz`; the 5.0 manual writes `ECP lanl2dz` |
| `ECP` with `auto` (default) | Q-Chem's default is **no** ECP, also for a def2 basis, so `auto` writes the line: `def2-ecp` for def2 bases with any element Rb-Rn, `fit-LANL2DZ` for LANL2DZ with any element from Na on (H-Ne are all-electron there), nothing otherwise. `none` is refused in those cases | §8.3, Q-Chem 5.1 (def2-ECP "needs to be used with Karlsruhe basis sets for elements Rb-Rn"); ECP guide, Q-Chem 5.1 (fit-LANL2DZ table); Examples 8.6/8.7, Q-Chem 5.3 (`ECP` and `BASIS` both set) |
| `SOLVENT_METHOD` | `pcm`, `smd` | §11.2, Q-Chem 5.3 — https://manual.q-chem.com/5.3/topic_solvation.html |
| `CIS_N_ROOTS` | integer > 0 turns on CIS/TDDFT | §7.2.7, Q-Chem 5.3 — https://manual.q-chem.com/5.3/sec_CIS-jobcontrol.html |
| `CIS_SINGLETS` / `CIS_TRIPLETS` | LOGICAL, default TRUE | Same |
| `RPA` | `true` = full TDDFT; omitted/FALSE = Tamm–Dancoff | Same; §6.3.3, Q-Chem 4.4 |
| `CIS_STATE_DERIV` | integer, state for excited-state gradient | §7.2.7 (5.3) |
| `POP_MULLIKEN` | LOGICAL/INTEGER, default TRUE; `2` = shell populations + excited-state charges | §10.2.2, Q-Chem 6.2 |
| `PRINT_ORBITALS` | INTEGER/LOGICAL; integer = number of virtual orbitals to print | §10.2.2, Q-Chem 6.2 |
| `MOLDEN_FORMAT` | `true` writes a Molden file | Attested in manual examples, §10.2.12 |

Notes:

- Functionals are always emitted via `METHOD`, never the legacy
  `EXCHANGE` variable: asterisk-marked functionals in §5.3.5 (6.2)
  cannot be used with `EXCHANGE`.
- `wB97X-D`, `wB97X-D3`, `B97-D` and `B97-D3(0)`, and with VV10
  `wB97X-V` and `B97M-V`, already contain a dispersion correction; the generator refuses to combine them with
  `DFT_D`.
- There is **no** `JOBTYPE` value for TDDFT and no `TDDFT` $rem
  variable; TDDFT is requested purely with the `CIS_*` variables.
- RI-MP2 is requested as `METHOD rimp2` (§6.6.5; Example 11.35, Q-Chem
  6.2) with the `rimp2-<basis>` auxiliary basis. The verified aux
  names exist only for cc-pVDZ/cc-pVTZ/aug-cc-pVDZ/aug-cc-pVTZ, so
  `aux_basis="auto"` with any other orbital basis is an error;
  `aux_basis="none"` emits no `AUX_BASIS`.
- EOM-CCSD / ADC(2) require at least one of `EE_SINGLETS` /
  `EE_TRIPLETS` > 0 for a closed shell and `EE_STATES` > 0 for an open
  one (the manual's examples always set them).

### METHOD values (functionals, §5.3.5 Q-Chem 6.2)

Shipped, spelled as in the manual's list: `HF`, `B3LYP`, `BLYP`,
`revPBE`, `BP86`, `PBE`, `PBE0`, `TPSS`, `TPSSh`, `SCAN`, `rSCAN`,
`r2SCAN`, `M06-L`, `M06`, `M06-2X`, `M06-HF`, `MN15`, `B97M-V`,
`B97-D`, `B97-D3(0)`, `CAM-B3LYP`, `wB97`, `wB97X`, `wB97X-D`,
`wB97X-D3`, `wB97X-V`, `LRC-wPBE`, `LC-wPBE08`.

Wave-function methods: `MP2` (§3.2 Example 3.13, 5.0), `rimp2`
(§6.6.5, 6.2), `CCSD`, `ccsd(t)` (§6.17.1, Q-Chem 5.4; §6.9.5, 5.3),
`EOM-CCSD` (§7.8.15, 5.2), `adc(2)` (§7.11.9, 5.3).

**Plain `LC-wPBE` is NOT in the manual's list** — only `LC-wPBE08`,
`LRC-wPBE` and `LRC-wPBEh` are — so it is not offered.

### BASIS names

| UI label | Emitted `BASIS` | Source |
|---|---|---|
| STO-3G | `STO-3G` | Table 7.2/8.2, Q-Chem 4.3 — https://manual.q-chem.com/4.3/sect0047.html |
| 6-31G(d) | `6-31G*` ⚠ | See note below |
| 6-31G(d,p) | `6-31G(d,p)` | Table 7.3/8.3, Q-Chem 5.1 — https://manual.q-chem.com/5.1/sect-basis_symbol.html |
| 6-31+G(d) | `6-31+G*` ⚠ | `6-31+G*` verbatim in Table 8.3 (5.1); same star-spelling rule as below |
| 6-311G(d,p) | `6-311G(d,p)` | Same table |
| def2-SVP | `def2-SVP` | §8.3.1, Q-Chem 5.4 — https://manual.q-chem.com/5.4/Ch8.S3.SS1.html |
| def2-TZVP | `def2-TZVP` | Same; verbatim in Example 12.19, Q-Chem 6.0 |
| cc-pVDZ | `cc-pVDZ` | Table 7.7, Q-Chem 4.3 |
| cc-pVTZ | `cc-pVTZ` | Same table |
| cc-pVQZ | `cc-pVQZ` | Same table; §8.3.1 (5.4) states cc-pVXZ for X = D, T, Q with aug- counterparts |
| aug-cc-pVDZ | `aug-cc-pVDZ` | Table 7.7, Q-Chem 4.3 |
| aug-cc-pVTZ | `aug-cc-pVTZ` | Same |
| aug-cc-pVQZ | `aug-cc-pVQZ` | Same (§8.3.1, 5.4) |
| LANL2DZ | `LANL2DZ` | §8.3.1–8.3.3, Q-Chem 5.0 (basis+ECP combination examples) |
| pcseg-1 / pcseg-2 | `pcseg-1` / `pcseg-2` | Table 8.8, Q-Chem 5.4: the manual states the segmented `pcseg-n` sets "should be preferred instead of pc-n" |
| pcSseg-2 | `pcSseg-2` | Verbatim in a Q-Chem 7.0 NMR example (`BASIS pcSseg-2`) |
| GEN | `GEN` + user `$basis` block | §8.3.1–8.3.3, Q-Chem 5.0 (ECP GEN route requires `BASIS GEN` with `$basis` and `$ecp` blocks) |

⚠ **`6-31G(d)` / `6-31+G(d)` are not verified verbatim `BASIS`
strings.** The basis tables list `6-31G*` / `6-31+G*` and the `(d,p)`
forms. The generator therefore emits the table-verified star
spellings for those labels — the identical sets (one set of d
functions on heavy atoms) — rather than guessing that the `(d)` forms
are accepted.

### Solvent sections

| Model | Emission | Source |
|---|---|---|
| PCM | `SOLVENT_METHOD pcm` + `$pcm` (`Theory CPCM` or `Theory IEFPCM`, `Method SWIG`, `Solver Inversion`) + `$solvent` (`Dielectric <value>`, default 78.39 = water) | Worked Example 7.6, Q-Chem 5.4 — https://manual.q-chem.com/5.4/subsec_tddft-cPCM.html ; `Theory iefpcm` verbatim in §11.2.4, Q-Chem 6.0 ("synonym for ssvpe") |
| SMD | `SOLVENT_METHOD smd` + `$smx` (`solvent <name>`) | Example 12.18, Q-Chem 5.4 — https://manual.q-chem.com/5.4/sect_eda2_sol.html ; solvent list = Table 11.7 / §11.2.8.1, Q-Chem 5.3, names entered with spaces and hyphens removed |

The shipped SMD list is the famous subset of Table 11.7 captured
verbatim: water, methanol, ethanol, 1-propanol, 2-propanol, acetone,
acetonitrile, benzene, toluene, dichloromethane, trichloromethane
(the table's name for chloroform), carbon tetrachloride,
tetrahydrofuran, diethyl ether, dimethyl sulfoxide,
dimethylformamide, hexane, cyclohexane, acetic acid, formic acid,
pyridine, aniline, nitromethane, nitrobenzene, fluorobenzene,
chlorobenzene, 1,4-dioxane. The emitted keyword is computed by the
manual's rule (strip spaces and hyphens), e.g. `dimethylsulfoxide`,
`carbontetrachloride`, `1,4dioxane`.

## House-convention alignment (non-Pro generators)

Per Hiro's instruction (2026-11-28), this plugin follows the existing
**non-Pro** input generators, not the Pro series. References read
2026-11-28: Psi4 / NWChem / MOPAC single-file plugins as registered
in `HiroYokoyama/moleditpy-plugins` (`REGISTRY/plugins.json` →
`plugins/<Name>_Input_Generator/*.py`), and the CP2K package plugin
(`HiroYokoyama/moleditpy_cp2k_input_generator`, cloned read-only).

Aligned:

- **Metadata** — `PLUGIN_NAME / PLUGIN_VERSION / PLUGIN_AUTHOR /
  PLUGIN_DESCRIPTION` in the registry description style ("Generates
  input files for Q-Chem quantum chemistry calculations."),
  `PLUGIN_SUPPORTED_MOLEDITPY_VERSION`, plus CP2K's
  `PLUGIN_CATEGORY = "Export"`, `PLUGIN_TAGS` and
  `PLUGIN_DEPENDENCIES` (now including `rdkit`, as in the siblings'
  registry entries).
- **Menu registration** — `initialize(context)` registers
  `context.add_export_action("Q-Chem Input...", ...)` (File → Export),
  exactly CP2K's pattern; `run(main_window)` remains as the host's
  automatic Plugins-menu entry and now works standalone (CP2K's
  `run` → `_open_dialog(mw)` shape).
- **Window management** — modeless dialog registered under a
  `WINDOW_ID` via `context.register_window`, reusing/raising an
  existing window. Closing only hides it, so it takes over the current
  molecule when it is opened again. While open it re-reads the molecule
  when it becomes active and before saving, keeping a charge,
  multiplicity or atom list that the user typed, with a note.
- **Molecule source** — the dialog now receives the host's **RDKit
  mol** (`context.current_molecule`, falling back to
  `mw.current_mol`) and reads symbols/conformer from it, exactly like
  Psi4/NWChem/MOPAC/CP2K. The previous duck-typed probe of invented
  attribute shapes (`get_current_molecule()`, `.atoms/.symbol/.coords`)
  did not match the real host API and was removed.
- **Charge / multiplicity** — auto-derived from the mol with the
  siblings' algorithm (formal charge; radical electrons with the
  electron-parity fix-up, so triplet O₂ is not written as a singlet),
  pre-checking Unrestricted for open shells.
- **Dialog layout** — 600×700 (the single-file siblings' size),
  `WindowMinMaxButtonsHint` + size grip, `QGroupBox` sections,
  monospace preview (CP2K), window title = `PLUGIN_NAME`.
- **Preview** — live-updating: every control is connected to
  `update_preview` (all references do this); the old manual
  "Update preview" button is gone.
- **Save flow** — default file name = current file's base name +
  `.in` (fallback `qchem_job.in`), filter `Q-Chem Input (*.in *.qin)`,
  writes the preview text, success `QMessageBox.information`
  ("File saved to …"), `OSError` → `QMessageBox.critical` — the
  Psi4/NWChem flow.
- **README** — restructured to the CP2K repo layout: badges, intro,
  "What it does", Install, Use (with the Export menu path), Notes,
  License.

Deliberately kept differences:

- **Package form factor** (not single-file). Psi4/NWChem/MOPAC are
  single-file because the registry repo hosts them directly; the
  repo-based non-Pro generators (CP2K, QE, VASP) are packages, and
  this plugin has its own repo. The pure-Python generator + tests
  architecture is also kept, as instructed.
- **Semver `0.1.0`** (not the single-file plugins' date versions
  `2026.11.14`): the repo-based siblings use semver (CP2K `0.12.0`),
  and Hiro fixed this release at 0.1.0.
- **Editable atoms text area** — the siblings take the molecule only
  from the host; this dialog prefills the same atoms into an editable
  area so a geometry can be pasted or tweaked (and so the dialog is
  usable before a 3D conversion exists). It is an addition, not a
  contradiction: the prefill comes from the host mol exactly as in
  the siblings.
- **No user presets and no "Submit to Cluster" (Job Manager) button**
  — both exist in the references, but they are outside this plugin's
  v0.1.0 scope (presets persist JSON beside the plugin file; cluster
  submission is a separate integration). Noted as future work, not
  silently dropped.
- **`PLUGIN_SUPPORTED_PYTHON_VERSION` / `PLUGIN_LICENSE`** are kept
  from the previous build (registry fields; harmless supersets of the
  siblings' in-file metadata).

## Excluded / unverified (deliberately not shipped)

- **Combined OPT+FREQ job** — no `JOBTYPE = OPTFREQ`-like value exists
  in the manual; FREQ is its own job type. Multi-job inputs with the
  `@@@` separator were not verified in this pass, so they are not
  generated. For a `TS` job the dialog therefore says that a FREQ job
  should come first (`GEOM_OPT_HESSIAN READ`).
- **Plain `LC-wPBE`** — not in the §5.3.5 list (only `LC-wPBE08`,
  `LRC-wPBE`, `LRC-wPBEh`); excluded. (`LRC-wPBEh` verified but not
  famous-scope; not shipped.)
- **Basis sets not captured verbatim in the manual text** —
  `def2-TZVPP`, `def2-QZVP` (Table 8.7 did not render as text),
  `6-31+G(d,p)`, `6-311++G(d,p)`, and Jensen `pc-1`/`pc-2` (Table 8.8
  did not render as text, and the manual prefers `pcseg-n` anyway).
  Excluded rather than guessed.
- **`$solvent` keywords beyond `Dielectric` and `OpticalDielectric`**
  — excluded. `OpticalDielectric` (§7.3.6, Q-Chem 6.3, Examples 7.9 and
  7.10) is written when TDDFT roots are requested in PCM.
- **SMD solvents beyond the captured Table 11.7 names** — the rest of
  the table was not captured verbatim; excluded.
- **PCM `Theory` values other than `CPCM` / `IEFPCM`** (`SSVPE`
  spelling itself not captured; IEFPCM is documented as its synonym)
  — excluded.
- **DFT-D variants beyond D3** — `EMPIRICAL_GRIMME` (D2),
  `EMPIRICAL_CHG`, `D3_CSO`, `D3_ZEROM`, `D3_BJM`, `D3_OP` verified to
  exist but not famous-scope defaults; excluded.
- **Raw `$rem` passthrough** — users can add raw extra `$rem` lines
  via `extra_rem` in the settings dataclass, which is their own
  responsibility to verify.
