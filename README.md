# Abaqus ODB Extractor

A desktop GUI tool for **batch extraction of load–displacement curves** from Abaqus `.odb` output files, with built-in plotting support.

> **Background** — This tool was originally developed to post-process bolted / pin-connected joint models built with quarter-symmetry. It automates extraction of relative slip between two measurement nodes and the corresponding reaction force, then scales the result to represent the full specimen. The tool has since been extended to support general load–displacement extraction from any Abaqus model.

---

## Features

- **Batch processing** — select a folder and process all `.odb` files in one click
- **Flexible node set selection** — specify any named node sets for displacement and force by keyword (case-insensitive partial match)
- **Displacement modes**
  - *Two-point relative displacement* — computes `|U_set1 − U_set2|` (e.g. slip across a joint)
  - *Single-point absolute displacement* — reads the displacement of one reference point directly
- **Configurable field outputs** — displacement component (U1/U2/U3), force field output name (RF, CFORCE, …), force component (Comp 1/2/3 or Magnitude)
- **Symmetry factor** — multiply the extracted force by a user-defined factor (e.g. `4.0` for a quarter-symmetry model, `1.0` for a full model)
- **Displacement cutoff** — automatically stop writing rows once displacement exceeds a user-defined limit
- **CSV export** — each `.odb` produces a `_LoadDisp.csv` alongside it, containing columns: `Frame`, `Time_s`, `Disp_mm`, `Force_kN`
- **Built-in plotting** — merged comparison plot or individual plots for all processed files
- **Stop button** — kill the background Abaqus process at any time

---

## Requirements

| Dependency | Notes |
|---|---|
| **Abaqus** (any recent version) | Must be accessible as `abaqus` on the system PATH |
| Python 3.9 + | For running the GUI directly from source |
| `customtkinter` | `pip install customtkinter` |
| `matplotlib` | `pip install matplotlib` |
| `pandas` | `pip install pandas` |

> If you are using the pre-built `.exe` release, no Python installation is required.

---

## Usage

### Run from source

```bash
python abaqus_odb_extractor.py
```

### Run from release EXE

Download the latest release `.exe` from the [Releases](../../releases) page and double-click.

---

## Configuration

All parameters are set in the GUI before clicking **Run**:

| Parameter | Default | Description |
|---|---|---|
| Step | `Step-1` | Abaqus step name to extract from |
| Mode | Two-point relative | How displacement is computed |
| Set 1 | `LSD1` | Node set keyword for displacement point 1 |
| Set 2 | `LSD2` | Node set keyword for displacement point 2 (relative mode only) |
| Displacement component | `U1` | Which DOF to read (U1/U2/U3) |
| Displacement limit | `1.5 mm` | Rows beyond this value are discarded |
| Force set | `RP_FIXED` | Node set keyword for the force reference point |
| Force field output | `RF` | Abaqus field output identifier |
| Force component | `Comp 1` | Which component of the force output to use |
| Symmetry factor | `4.0` | Force multiplier (use `1.0` for full models) |

Node set matching is **keyword-based and case-insensitive** — you only need to type part of the set name.

---

## Output

Each processed `.odb` file produces a CSV next to it:

```
my_model_LoadDisp.csv
```

| Column | Unit | Description |
|---|---|---|
| `Frame` | — | Abaqus frame index (0-based) |
| `Time_s` | s | Frame time value (`frame.frameValue`) |
| `Disp_mm` | mm | Computed displacement |
| `Force_kN` | kN | Computed force (after symmetry factor and unit conversion) |

---

## Version History

| Version | Notes |
|---|---|
| v0.13.3 | Initial public release. Hardcoded for two-point relative displacement, quarter-symmetry reaction force (×4), outputs `Frame`, `Time_s`, `Slip_mm`, `Force_kN`. |
| v1.0.0 | General-purpose release. All extraction parameters (sets, field outputs, components, symmetry factor, displacement mode) are user-configurable via GUI. |

---

## Author

**Frank Lai**  
*Structural / Connection Engineering Research*

---

## License

MIT License — free to use, modify, and distribute with attribution.
