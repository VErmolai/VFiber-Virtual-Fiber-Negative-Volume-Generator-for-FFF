# Virtual Fiber Generator

A standalone Python application with a graphical interface that reinforces **Fused Filament Fabrication (FFF / FDM)** parts by generating a field of random, fiber-like cylinders and exporting them as a single STL **negative volume**. Imported into any modern slicer, this geometry turns into a network of closed, solid perimeter walls inside the part — adding stiffness and strength **without changing the printer, the firmware, or the material**.

The tool is slicer-agnostic and requires no special hardware: the output is just an STL file you add to your body as a *Negative Volume*.

---

## How it works — the resolution-mismatch mechanism

The reinforcement relies on a deliberate mismatch between two length scales:

- the **slicer's geometric resolution** (e.g. ~0.012 mm in OrcaSlicer), and
- the **printer's minimum reproducible feature**, set by the nozzle (e.g. 0.4 mm).

Each cylinder ("virtual fiber") is generated with a diameter **between these two limits** — large enough for the slicer to register its boundary, but too small to be printed as an open void. As a result, the slicer does not cut a channel: it reads each cylinder boundary as an **extra closed perimeter** and fills it with solid extrusion. The body of the part fills with closed internal walls that raise the local solid fraction along the chosen direction.

Because these walls are printed from the same filament as the rest of the part, they are best understood as **engineered internal walls**, not as a true fiber–matrix composite. The reinforcement is *geometric* — it scales with the amount and the alignment of the added wall material — so orientation control is the most important parameter.

> The method builds on the original "virtual fiber" idea by Adrian Bowyer (RepRap Ltd., 2018) and turns it into a controllable, parameterized workflow with a graphical interface.

---

## Features

- **Graphical interface** (Tkinter) organized into five tabs, with a hover tooltip on every field.
- **Volume control** — define the X / Y / Z bounding box (in mm) in which fibers are placed.
- **Two ways to set the fiber count** — an exact number, or a volumetric density (`count = box volume × density`).
- **Length distributions** — Gaussian (bell curve), uniform, or fixed.
- **Full 3D orientation control** — independent **elevation** (angle from the horizontal plane) and **azimuth** (in-plane direction) ranges, plus one-click presets (mostly flat, mostly vertical, 45° diagonal, along X, along Y, etc.).
- **Three placement algorithms** — uniform random, grid-jitter, and Poisson-disk — with an optional minimum-spacing rule that applies to all of them.
- **Boundary clipping** — fibers are trimmed to the bounding box with a 3D Liang–Barsky line-clipping routine.
- **Reproducible output** — a fixed random seed reproduces any configuration exactly.
- **Standard STL export** — drop it into any slicer as a negative volume.
- **Live progress log** — generation runs in a background thread, so the window stays responsive.

---

## Requirements

- **Python 3.8+**
- [`trimesh`](https://trimesh.org/) — mesh creation and STL export
- [`numpy`](https://numpy.org/) — numerics
- [`Pillow`](https://python-pillow.org/) *(optional)* — only needed to display/resize the logo banner; the tool runs fine without it

Tkinter ships with most Python installations (on some Linux distributions install `python3-tk`).

---

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/virtual-fiber-generator.git
cd virtual-fiber-generator

# 2. Install dependencies
pip install trimesh numpy Pillow
```

*(Optional)* Place a `logo.png` next to the script to show it as a banner in the window.

---

## Usage

```bash
python generate_fibres.py
```

1. A window opens. Fill in your parameters across the five tabs (hover over any label or field for a detailed description).
2. Click **⚙ Generate Fibres**. Progress appears in the log at the bottom.
3. The tool writes an STL file (default: `fibres.stl`) to the location you choose.

### Importing into your slicer

1. Add your main body STL to the build plate.
2. **Right-click the body → Add Part → Negative Volume.**
3. Select the generated STL (`fibres.stl`).
4. Slice. The slicer renders the fiber boundaries as solid perimeter walls automatically.

> **Tip:** Align the origin `(0, 0, 0)` of your body in the slicer with the **Min** values you set in the *Volume* tab, otherwise the fibers will appear offset from the part.

---

## Parameter reference

### Tab 1 — Volume & Count
| Parameter | Meaning |
|---|---|
| **X / Y / Z range (Min, Max)** | The bounding box (mm) inside which fiber centers are placed. Match it to the bounds of your body. |
| **Exact number of fibers** | Generate precisely this many fibers, regardless of box size. |
| **Calculate from density** | `count = X range × Y range × Z range × density` (fibers/mm³). Scales automatically with the box. |
| **Use a fixed seed / Seed value** | When enabled, the same seed reproduces the identical fiber pattern every run. |

### Tab 2 — Geometry
| Parameter | Meaning |
|---|---|
| **Diameter (mm)** | Cylinder diameter. For the reinforcement effect, keep it **above the slicer resolution but below the nozzle width** (typically a few tenths of a mm). |
| **Length mode** | `gaussian` (mean + std deviation), `uniform` (min–max), or `fixed`. |
| **Cylinder faces** | Polygon faces per cylinder cross-section. 12 is a good balance of smoothness vs. file size. |

### Tab 3 — Orientation
| Parameter | Meaning |
|---|---|
| **Elevation range (°)** | Angle from the flat XY plane. 0° = horizontal, 90° = vertical. Each fiber's elevation is also randomly flipped up/down. |
| **Azimuth range (°)** | Compass direction in the XY plane. 0° = along X, 90° = along Y. |
| **Presets** | Quick buttons: *Fully random, Mostly flat, Mostly vertical, 45° diagonal*; *All directions, Along X, Along Y*. |

### Tab 4 — Algorithm & Spacing
| Parameter | Meaning |
|---|---|
| **Algorithm** | `uniform` (fast, random), `grid_jitter` (even coverage, no gaps), `poisson_disk` (guaranteed minimum spacing, most regular). |
| **Minimum spacing (mm)** | Minimum distance between fiber centers (applies to all algorithms). For Poisson-disk this *is* the Poisson radius. |
| **Jitter factor** | Grid-jitter only: 0 = perfect grid, 1 = fully random. |
| **Clip fibers to box** | Trim any fiber portion that sticks outside the bounding box. |

### Tab 5 — Output
| Parameter | Meaning |
|---|---|
| **Output file** | Path/filename for the exported STL (default `fibres.stl`). |

---

## Practical guidance

- **Align fibers with the expected load.** Because the effect is geometric, walls along the load path carry load, while transverse walls mainly interrupt the infill. Misaligned fibers waste material at best and can weaken the part at worst.
- **Budget material with count and diameter.** These two parameters control how much solid wall material is added (and therefore the mass overhead).
- **Use the placement algorithm to manage print time.** It has little effect on mass or strength, but a strong effect on print time — **Poisson-disk** generally gives the most efficient toolpaths, **grid-jitter** the least.

---

## Background and validation

This tool was developed and characterized in the following work, which quantifies the build cost (added mass and print time) of the generated geometry across a Taguchi L9 parameter study on PET specimens:

> A.-I. Irimia, E. Ermolai, N.R. Mititelu, C.G. Gradinaru, M.A. Mihalache, M. Popa, V. Ermolai, *Virtual Fiber-induced Perimeter Generation as a Structural Reinforcement Strategy for Fused Filament Fabrication.* "Gheorghe Asachi" Technical University of Iași.

If you use this tool in your work, please cite the paper above.

---

## License

Released under the **GNU General Public License (GPL)**. See `LICENSE` for details.

---

## Acknowledgments

- Adrian Bowyer / RepRap Ltd. for the original "Fibre" concept (https://reprapltd.com/fibre/).
- Built with [trimesh](https://trimesh.org/) and [NumPy](https://numpy.org/).
