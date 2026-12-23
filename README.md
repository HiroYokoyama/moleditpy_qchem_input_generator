# Q-Chem Input Generator

[![Python CI](https://github.com/HiroYokoyama/moleditpy_qchem_input_generator/actions/workflows/tests.yml/badge.svg)](https://github.com/HiroYokoyama/moleditpy_qchem_input_generator/actions/workflows/tests.yml)
[![GitHub tag](https://img.shields.io/github/v/tag/HiroYokoyama/moleditpy_qchem_input_generator?label=version)](https://github.com/HiroYokoyama/moleditpy_qchem_input_generator/tags)
[![GitHub Downloads](https://img.shields.io/github/downloads/HiroYokoyama/moleditpy_qchem_input_generator/total)](https://github.com/HiroYokoyama/moleditpy_qchem_input_generator/releases)

A [MoleditPy](https://github.com/HiroYokoyama/python_molecular_editor) plugin that
writes **[Q-Chem](https://www.q-chem.com/)** input files from the molecule currently open in MoleditPy,
with a live preview of the complete input before you save.

## What it does

- **Job types** — single point (`SP`), geometry optimisation (`OPT`),
  frequencies (`FREQ`), analytical forces (`FORCE`), transition-state
  search (`TS`) and NMR chemical shifts (`NMR`)
- **Methods** — HF; the famous DFT functionals (B3LYP, PBE, PBE0, BLYP,
  revPBE, BP86, TPSS, TPSSh, SCAN, rSCAN, r2SCAN, M06-L, M06, M06-2X,
  M06-HF, MN15, B97M-V, B97-D, CAM-B3LYP, ωB97 family, LRC-ωPBE,
  LC-ωPBE08); MP2, RI-MP2 (with the matching `rimp2-*` auxiliary
  basis), CCSD, CCSD(T), EOM-CCSD and ADC(2) with EE state counts, and
  frozen core (`N_FROZEN_CORE`)
- **Basis sets** — STO-3G, 6-31G(d), 6-31G(d,p), 6-31+G(d),
  6-311G(d,p), def2-SVP, def2-TZVP, cc-pVDZ/VTZ/VQZ, aug-cc-pVDZ/VTZ/VQZ,
  LANL2DZ, Jensen pcseg-1/pcseg-2/pcSseg-2, and user-defined `GEN`
  (with a `$basis` block)
- **ECPs** — fit-LANL2DZ (LANL2DZ for Q-Chem 5.0 and older), HWMB,
  SBKJC, CRENBS, CRENBL, SRLC, SRSC, LACVP, def2-ecp, and user-defined `GEN` (with an `$ecp` block). The default
  `auto` writes the matching ECP when a def2 basis (Rb to Rn) or LANL2DZ
  (Na and heavier) needs one
- **SCF controls** — `MAX_SCF_CYCLES`, `SCF_CONVERGENCE`, `THRESH`
- **Charge / multiplicity** read from the molecule (radical-aware, so
  triplet O₂ is not written as a singlet); unrestricted SCF for open
  shells
- **Empirical dispersion** — DFT-D3 (recommended), D3(0), D3(BJ);
  refused for functionals that already contain a dispersion correction
- **Solvents** — CPCM and IEFPCM (with dielectric constant) and SMD
  with the manual's full solvent list
- **Excited states** — TDDFT/TDA via the `CIS_*` variables (roots,
  singlets/triplets, full TDDFT or Tamm–Dancoff)
- **Population / output** — `POP_MULLIKEN` (including shell
  populations), `PRINT_ORBITALS`, `MOLDEN_FORMAT`

## Install

Plugin Manager → install from the MoleditPy plugin registry, or drop
the `qchem_input_generator` folder into your MoleditPy plugins directory.

## Use

**File → Export → Q-Chem Input...** (or the Plugins menu entry).
Pick the job settings — the preview updates live — then
**Save Input File...**. The default file name is the currently open
file's base name with a `.in` extension.

## Notes

- All keywords were verified against the official Q-Chem User's
  Manual; see [design.md](design.md) for the verified keyword table,
  sources, and what was deliberately excluded as unverified.
- Two spelling caveats: the manual's basis tables do not list the bare
  strings `6-31G(d)` / `6-31+G(d)` — they list `6-31G*` / `6-31+G*` for
  the same basis sets — so those options write the star spellings.
- There is no combined optimisation+frequency job type in Q-Chem;
  run a separate `FREQ` job on the optimised geometry.
- The generated input was not tested against a Q-Chem executable
  (Q-Chem is commercial software).

## License

LGPL-3.0-or-later. See `LICENSE` / `COPYING`.
