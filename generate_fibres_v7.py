"""
generate_fibres.py  —  Random fibre generator for slicer (Negative Volume)
                        with graphical parameter window and university branding

HOW TO USE
──────────
1. Place 'logo.png' (provided) in the same folder as this script.
2. Run:   python generate_fibres.py
3. A window opens — fill in your parameters and click "Generate Fibres".
   Hover over any label or field to read a detailed description.
4. In your slicer: right-click your body → Add Part → Negative Volume
   → select the STL file you saved.

DEPENDENCIES
────────────
    pip install trimesh numpy Pillow

Licence: GPL
"""

import os
import random
import math
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

try:
    import numpy as np
    import trimesh
except ImportError:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "Missing libraries",
        "Please run this command in your terminal first:\n\n"
        "    pip install trimesh numpy Pillow\n\nThen restart the script."
    )
    sys.exit()

# Pillow is optional — needed for JPG/BMP and for resizing any image.
# Without it, the script still works with PNG/GIF at their native size.
try:
    from PIL import Image, ImageTk
    _PIL_OK = True
except ImportError:
    _PIL_OK = False


# ══════════════════════════════════════════════════════════════════════════════
#  CUSTOMIZATION  —  edit these lines to brand the window                      
# ══════════════════════════════════════════════════════════════════════════════

# Optional text shown BELOW the logo (leave "" since the logo already contains
# the university name).
UNIVERSITY_NAME     = ""
UNIVERSITY_SUBTITLE = ""

# Height (in pixels) to which the logo is scaled. Width adjusts automatically
# to preserve the aspect ratio. Requires Pillow.
LOGO_HEIGHT         = 120

# Background colour of the header banner. Set to match your logo's background
# ("black" for the TUIASI logo). Use None to use the default window colour.
HEADER_BG           = "black"

# Text colours used inside the banner (only matter if UNIVERSITY_NAME /
# UNIVERSITY_SUBTITLE are non-empty).
HEADER_FG_TITLE     = "white"
HEADER_FG_SUBTITLE  = "#bbb"

# The script automatically searches these filenames in its own folder.
LOGO_CANDIDATES = ["logo.png", "logo.jpg", "logo.jpeg", "logo.gif", "logo.bmp"]


# ══════════════════════════════════════════════════════════════════════════════
#  LOGO LOADING                                                                
# ══════════════════════════════════════════════════════════════════════════════

def _candidate_dirs():
    """Folders in which to look for the logo file."""
    dirs = []
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):
            dirs.append(sys._MEIPASS)          # PyInstaller bundle temp dir
        dirs.append(os.path.dirname(sys.executable))  # folder next to exe
    else:
        dirs.append(os.path.dirname(os.path.abspath(__file__)))
    return dirs


def _find_logo_path():
    for folder in _candidate_dirs():
        for name in LOGO_CANDIDATES:
            candidate = os.path.join(folder, name)
            if os.path.isfile(candidate):
                return candidate
    return None


def load_logo_image():
    """Return a tk-compatible image ready to be shown, or None."""
    path = _find_logo_path()
    if not path:
        return None
    if _PIL_OK:
        try:
            img = Image.open(path)
            w, h = img.size
            new_h = LOGO_HEIGHT
            new_w = max(1, int(w * new_h / h))
            img = img.resize((new_w, new_h), Image.LANCZOS)
            return ImageTk.PhotoImage(img)
        except Exception as e:
            print(f"[logo] Pillow failed to load {path}: {e}")
            return None
    try:
        return tk.PhotoImage(file=path)
    except Exception as e:
        print(f"[logo] tkinter failed to load {path}: {e}\n"
              "      Install Pillow for full format support:  pip install Pillow")
        return None


# ══════════════════════════════════════════════════════════════════════════════
#  TOOLTIPS                                                                    
# ══════════════════════════════════════════════════════════════════════════════

class Tooltip:
    """Hover tooltip with a 400 ms delay."""
    def __init__(self, widget, text):
        self.widget = widget
        self.text   = text
        self.tip    = None
        self.after_id = None
        widget.bind("<Enter>", self._schedule)
        widget.bind("<Leave>", self._hide)
        widget.bind("<ButtonPress>", self._hide)

    def _schedule(self, _=None):
        self._cancel()
        self.after_id = self.widget.after(400, self._show)

    def _cancel(self):
        if self.after_id:
            self.widget.after_cancel(self.after_id)
            self.after_id = None

    def _show(self):
        if self.tip or not self.text:
            return
        x = self.widget.winfo_rootx() + 24
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tk.Label(tw, text=self.text, justify="left",
                 background="#fffbe6", foreground="#222",
                 relief="solid", borderwidth=1,
                 font=("Segoe UI", 9), wraplength=380,
                 padx=8, pady=6).pack()

    def _hide(self, _=None):
        self._cancel()
        if self.tip:
            self.tip.destroy()
            self.tip = None


def tip(widget, text):
    Tooltip(widget, text)
    return widget


# ══════════════════════════════════════════════════════════════════════════════
#  TOOLTIP TEXTS                                                               
# ══════════════════════════════════════════════════════════════════════════════

TT = {
    "volume_x":
        "X axis of the generation box, in millimetres.\n\n"
        "What it does:\n"
        "Defines the range along X inside which fibre centres will be placed.\n\n"
        "Effect of changing it:\n"
        "• Wider range → fibres spread over a larger X distance (more coverage).\n"
        "• Narrower range → fibres concentrated in a thin slab along X.\n\n"
        "Tip: set Min and Max to match the X bounds of your body in the slicer.\n"
        "Example: if the body occupies X = 0 – 40 mm, use Min=0, Max=40.",
    "volume_y":
        "Y axis of the generation box, in millimetres.\n\n"
        "Same role as X, but for the Y direction.\n"
        "A longer Y extent is typical for flat, plate-like parts.\n\n"
        "Tip: the origin (0,0,0) of this box should match the corner of\n"
        "your body in the slicer, otherwise fibres will appear misaligned.",
    "volume_z":
        "Z axis (height) of the generation box, in millimetres.\n\n"
        "Defines the vertical extent of the fibre pattern.\n\n"
        "Effect of changing it:\n"
        "• Taller range → fibres distributed through the whole print height.\n"
        "• Short range → fibres sit only in a horizontal layer of the print.\n\n"
        "Example: Min=0, Max=5 places all fibres in the bottom 5 mm only.",
    "count_mode_number":
        "Use this when you want to set the number of fibres DIRECTLY.\n\n"
        "Type the exact total — the script will generate precisely that many.\n"
        "Useful when you already know how many fibres you want, regardless\n"
        "of box size.",
    "count_mode_density":
        "Use this when you want the number of fibres to SCALE with volume.\n\n"
        "The total count is calculated automatically as:\n"
        "        count = box volume × density\n\n"
        "So enlarging or shrinking the box will give proportionally more\n"
        "or fewer fibres without touching the density value.",
    "number":
        "The total number of virtual fibres to generate.\n\n"
        "Effect of changing it:\n"
        "• Higher count → denser fibre network, more voids in the body,\n"
        "  lighter & more anisotropic print.\n"
        "• Lower count → sparser pattern, stronger body, fewer voids.\n\n"
        "Typical values:\n"
        "• 20–50     → light reinforcement / decorative effect.\n"
        "• 100–300   → typical fibre-composite simulation.\n"
        "• 500+      → very dense (may noticeably weaken the part).\n\n"
        "Note: more fibres = bigger STL file = slower slicing.",
    "density":
        "How many fibres per cubic millimetre of box volume.\n"
        "Total count = (X range) × (Y range) × (Z range) × density.\n\n"
        "Effect of changing it:\n"
        "• Higher density → more fibres per unit volume (busier pattern).\n"
        "• Lower density → fewer fibres (more open structure).\n\n"
        "Typical values:\n"
        "• 0.0001 → very sparse, decorative.\n"
        "• 0.001  → good default (152 fibres in a 40×100×38 mm box).\n"
        "• 0.005+ → very dense; may be slow to generate and print.",
    "use_seed":
        "A seed is a starting number for the random generator.\n\n"
        "• Checked → same seed produces the exact same fibre pattern every\n"
        "  time the script is run. Useful for reproducible results.\n"
        "• Unchecked → every run produces a completely new random pattern.\n\n"
        "Tip: tick this while dialling in other parameters, then untick to\n"
        "quickly browse many random variants.",
    "seed":
        "The number used to initialise the random generator.\n\n"
        "Effect of changing it:\n"
        "• Same value + same other parameters → identical result every run.\n"
        "• Different value → completely different random arrangement,\n"
        "  even if everything else is identical.\n\n"
        "Any whole number works (e.g. 7, 42, 100, 2024).",
    "diameter":
        "The thickness of each fibre (cylinder diameter), in millimetres.\n\n"
        "Effect of changing it:\n"
        "• Larger diameter → bigger voids, more material removed, lighter\n"
        "  print but weaker.\n"
        "• Smaller diameter → thinner voids, lighter effect on strength.\n\n"
        "Typical values:\n"
        "• 0.4–0.6 mm → fine, barely visible structure.\n"
        "• 0.8–1.2 mm → realistic fibre-like voids (default ≈ 1.0).\n"
        "• 2 mm +      → clearly visible channels, decorative effect.\n\n"
        "Warning: do not set the diameter smaller than your nozzle width\n"
        "(usually 0.4 mm) — the slicer may ignore or mis-render the voids.",
    "length_mode":
        "How the length of each fibre is randomly chosen.\n\n"
        "• Gaussian (bell curve) → most fibres near the mean length, fewer\n"
        "  very short or very long ones. Realistic for natural composites.\n\n"
        "• Uniform → every length between min and max is equally likely.\n"
        "  Good for a controlled spread with hard limits.\n\n"
        "• Fixed → all fibres exactly the same length. Gives a very regular,\n"
        "  repeatable pattern.",
    "mean_length":
        "Average fibre length (centre of the Gaussian bell curve), in mm.\n\n"
        "Effect of changing it:\n"
        "• Higher mean → longer typical fibres, more overlap, longer voids.\n"
        "• Lower mean → shorter fibres, more localised voids, more of them\n"
        "  can fit without crossing each other.\n\n"
        "Typical values:\n"
        "• 5–10 mm   → short-fibre composite (chopped strand).\n"
        "• 15–25 mm  → medium-fibre (default ≈ 20).\n"
        "• 30 mm +   → long-fibre / near-continuous pattern.",
    "sd_length":
        "How much fibre lengths vary around the mean (standard deviation).\n"
        "About 68 % of fibres fall within mean ± std deviation.\n\n"
        "Effect of changing it:\n"
        "• Higher → more variety (very short and very long fibres both appear).\n"
        "• Lower  → lengths grouped tightly around the mean.\n"
        "• 0      → all fibres exactly at the mean (same as 'Fixed' mode).\n\n"
        "Typical values:\n"
        "• 0–2 mm   → almost uniform length.\n"
        "• 5–8 mm   → moderate variability (default ≈ 8).\n"
        "• 10 mm +  → highly variable, may hit the 'positive length only' filter.",
    "length_min":
        "Shortest allowed fibre length (Uniform mode), in mm.\n\n"
        "No fibre will be shorter than this.\n"
        "Raise it to prevent tiny fibres that may be below print resolution.",
    "length_max":
        "Longest allowed fibre length (Uniform mode), in mm.\n\n"
        "No fibre will be longer than this.\n\n"
        "Effect of changing it:\n"
        "• Larger value → more overlap between fibres.\n"
        "• Smaller value → more isolated, independent voids.\n\n"
        "If Min = Max, the result is identical to 'Fixed' mode.",
    "fixed_length":
        "Every fibre will be exactly this length (Fixed mode), in mm.\n\n"
        "Effect of changing it:\n"
        "• Larger value → longer voids, more overlap between fibres.\n"
        "• Smaller value → shorter, more scattered voids.",
    "cyl_sections":
        "Number of flat polygon faces used to approximate the round\n"
        "cross-section of each cylinder.\n\n"
        "Effect of changing it:\n"
        "• Higher → smoother/rounder cylinders, BIGGER file, slower generation.\n"
        "• Lower  → angular/faceted cylinders, SMALLER file, faster.\n\n"
        "Typical values:\n"
        "•  6–8  → octagonal, visibly faceted but tiny file.\n"
        "• 12    → good balance, default.\n"
        "• 16–24 → very smooth, noticeably larger file.\n"
        "• 32 +  → overkill — rarely visible in final prints.\n\n"
        "Tip: since fibres are invisible voids inside the plastic, 12 is\n"
        "usually more than enough.",
    "elev_range":
        "Elevation is the angle between the fibre and the flat XY plane.\n"
        "  0°  → fibre lies perfectly horizontal.\n"
        "  90° → fibre stands perfectly vertical.\n\n"
        "Effect of the range you pick:\n"
        "• Wide range (0–90°) → isotropic (fibres in every direction).\n"
        "• Near 0° (e.g. 0–15°) → mostly horizontal.\n"
        "• Near 90° (e.g. 75–90°) → mostly vertical: creates through-thickness\n"
        "  voids that can significantly affect interlayer strength.\n"
        "• Narrow middle band (40–50°) → all fibres diagonal.\n\n"
        "Physical meaning:\n"
        "The elevation of each fibre is also randomly flipped up or down,\n"
        "so a '0–10°' range means ±10° from horizontal.",
    "elev_min":
        "Lowest elevation angle allowed, in degrees (0–90).\n\n"
        "• 0°  → horizontal fibres are possible.\n"
        "• 90° → only (nearly) vertical fibres are allowed.\n\n"
        "Must be ≤ the Max value.",
    "elev_max":
        "Highest elevation angle allowed, in degrees (0–90).\n\n"
        "• 90° → vertical fibres are allowed.\n"
        "• Low value → fibres forced to be nearly horizontal.\n\n"
        "Must be ≥ the Min value.",
    "azim_range":
        "Azimuth is the compass direction of the fibre in the horizontal plane.\n"
        "  0°   → along the X axis.\n"
        "  90°  → along the Y axis.\n"
        "  180° → along the negative X direction.\n"
        "  270° → along the negative Y direction.\n\n"
        "Effect of the range you pick:\n"
        "• Full (0–360°) → fibres point in every horizontal direction.\n"
        "• Narrow band around 0° → fibres aligned with the X axis.\n"
        "• Narrow band around 90° → fibres aligned with the Y axis.\n\n"
        "Use this together with elevation for full orientation control,\n"
        "e.g. 'horizontal + along Y' mimics unidirectional Y-plies.",
    "azim_min":
        "Lowest azimuth angle allowed, in degrees (0–360).\nMust be ≤ the Max value.",
    "azim_max":
        "Highest azimuth angle allowed, in degrees (0–360).\nMust be ≥ the Min value.",
    "algo":
        "The rule used to decide WHERE each fibre centre goes in the volume.\n\n"
        "• Uniform random → every point in the box has an equal chance.\n"
        "  Fast and simple, but fibres can cluster or leave empty gaps.\n\n"
        "• Grid jitter → starts from a perfect 3D grid, then displaces each\n"
        "  point by a random amount. Produces more even coverage than\n"
        "  uniform, with no obvious clusters or gaps.\n\n"
        "• Poisson disk → guarantees a minimum distance between any two\n"
        "  centres. The most physically realistic choice, but slower.",
    "jitter":
        "Controls how far each grid point is allowed to move from its\n"
        "ideal position. Only used with the 'Grid jitter' algorithm.\n\n"
        "Effect of changing it:\n"
        "• 0.0 → perfect grid, rigidly regular pattern.\n"
        "• 0.3 → subtle jitter, still clearly grid-like.\n"
        "• 0.6 → moderate randomness, grid only faintly visible.\n"
        "• 1.0 → full cell displacement — nearly indistinguishable from\n"
        "  Uniform random.\n\n"
        "Typical value: 0.7–0.9 → natural-looking with even coverage.",
    "min_spacing":
        "Minimum allowed distance between any two fibre centres, in mm.\n"
        "Applies to ALL algorithms.\n\n"
        "Effect of changing it:\n"
        "• 0 (off) → fibres can be placed anywhere, including overlapping.\n"
        "• Small (1–3 mm) → prevents fibres from bunching together.\n"
        "• Medium (5–10 mm) → fibres are clearly separated, evenly spread.\n"
        "• Large (15+ mm) → very spread-out fibres. Warning: if the value\n"
        "  is too large for the volume and fibre count, fewer fibres than\n"
        "  requested will be placed (you'll see a warning in the log).\n\n"
        "With the 'Poisson disk' algorithm this value IS the Poisson radius.\n"
        "With 'Uniform' or 'Grid jitter' it acts as a rejection filter.",
    "clip":
        "When checked, each fibre is trimmed so that it stays inside the\n"
        "defined volume box.\n\n"
        "Effect:\n"
        "• Checked → every fibre axis is clipped to the box boundaries.\n"
        "  Fibres near the edges become shorter; fibres entirely outside\n"
        "  are skipped.  The output STL fits inside your volume (apart\n"
        "  from a very small overshoot equal to the fibre radius, where\n"
        "  the cylinder end-caps are slightly wider than the axis).\n"
        "• Unchecked → each fibre keeps its full generated length, even\n"
        "  if that pushes it outside the box.  The output STL may be\n"
        "  noticeably larger than the volume you specified.\n\n"
        "Tip: leave this checked for proper fibre containment.  Uncheck\n"
        "only if you intentionally want fibres to poke outside the body.",
    "output":
        "Full path + filename where the STL will be saved.\n\n"
        "By default 'fibres.stl' is saved in the same folder as this script.\n"
        "Click 'Browse …' to pick a different folder or name.",
    "generate":
        "Click to start generating the STL file.\n"
        "Progress appears in the log below.\n"
        "The window stays responsive while generating.",
}


# ══════════════════════════════════════════════════════════════════════════════
#  TUIASI FIBER GENERATION                                                            
# ══════════════════════════════════════════════════════════════════════════════

def _seed_all(seed):
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)


def sample_length(p):
    mode = p["length_mode"]
    if mode == "gaussian":
        v = -1.0
        while v <= 0:
            v = random.gauss(p["mean_length"], p["sd_length"])
        return v
    elif mode == "uniform":
        return random.uniform(p["length_min"], p["length_max"])
    else:
        return p["fixed_length"]


def sample_direction(p):
    elev_lo = math.radians(max(0.0, p["elev_min"]))
    elev_hi = math.radians(min(90.0, p["elev_max"]))
    azim_lo = math.radians(p["azim_min"])
    azim_hi = math.radians(p["azim_max"])
    sin_lo, sin_hi = math.sin(elev_lo), math.sin(elev_hi)
    elev = math.asin(random.uniform(sin_lo, sin_hi))
    azim = random.uniform(azim_lo, azim_hi)
    if random.random() < 0.5:
        elev = -elev
    return np.array([
        math.cos(elev)*math.cos(azim),
        math.cos(elev)*math.sin(azim),
        math.sin(elev),
    ])


def _box_vol(p):
    return ((p["x_max"]-p["x_min"]) *
            (p["y_max"]-p["y_min"]) *
            (p["z_max"]-p["z_min"]))


def _compute_number(p):
    if p["count_mode"] == "number":
        return max(1, int(p["number"]))
    return max(1, int(_box_vol(p) * p["density"]))


def _candidate(p):
    return np.array([
        random.uniform(p["x_min"], p["x_max"]),
        random.uniform(p["y_min"], p["y_max"]),
        random.uniform(p["z_min"], p["z_max"]),
    ])


def _uniform(n, p, log):
    min_d = p["min_spacing"]
    if min_d <= 0:
        return [_candidate(p) for _ in range(n)]
    pts, attempts, max_att = [], 0, n * 150
    while len(pts) < n and attempts < max_att:
        c = _candidate(p)
        if all(np.linalg.norm(c - q) >= min_d for q in pts):
            pts.append(c)
        attempts += 1
    if len(pts) < n:
        log(f"  [warning] Uniform + spacing {min_d}: placed {len(pts)}/{n} "
            f"fibres before running out of attempts.")
    return pts


def _grid_jitter(n, p, log):
    lx = p["x_max"]-p["x_min"]
    ly = p["y_max"]-p["y_min"]
    lz = p["z_max"]-p["z_min"]
    cell = (_box_vol(p) / n) ** (1/3)
    nx = max(1, round(lx/cell))
    ny = max(1, round(ly/cell))
    nz = max(1, round(lz/cell))
    cx, cy, cz = lx/nx, ly/ny, lz/nz
    jf = p["jitter_factor"]
    min_d = p["min_spacing"]

    pts = []
    cells = [(ix, iy, iz) for ix in range(nx)
                          for iy in range(ny)
                          for iz in range(nz)]
    random.shuffle(cells)
    for (ix, iy, iz) in cells:
        placed = False
        for _ in range(10 if min_d > 0 else 1):
            jx = (ix+0.5 + random.uniform(-0.5, 0.5)*jf)*cx
            jy = (iy+0.5 + random.uniform(-0.5, 0.5)*jf)*cy
            jz = (iz+0.5 + random.uniform(-0.5, 0.5)*jf)*cz
            c = np.array([
                p["x_min"]+max(0, min(lx, jx)),
                p["y_min"]+max(0, min(ly, jy)),
                p["z_min"]+max(0, min(lz, jz)),
            ])
            if min_d <= 0 or all(np.linalg.norm(c-q) >= min_d for q in pts):
                pts.append(c); placed = True
                break
        if not placed:
            continue
        if len(pts) >= n:
            break
    if len(pts) < n:
        shortfall = n - len(pts)
        log(f"  [warning] Grid jitter + spacing {min_d}: placed {len(pts)}/{n}. "
            f"Adding {shortfall} uniform point(s).")
        pts += _uniform(shortfall, p, log)
    return pts[:n]


def _poisson_disk(n, p, log):
    min_d = p["min_spacing"] if p["min_spacing"] > 0 else 5.0
    if p["min_spacing"] <= 0:
        log("  [info] Poisson disk requires a spacing > 0. Using 5 mm default.")
    pts, attempts, max_att = [], 0, n * 100
    while len(pts) < n and attempts < max_att:
        c = _candidate(p)
        if all(np.linalg.norm(c - q) >= min_d for q in pts):
            pts.append(c)
        attempts += 1
    if len(pts) < n:
        short = n - len(pts)
        log(f"  [warning] Poisson disk (spacing {min_d} mm): "
            f"placed {len(pts)}/{n}. Adding {short} uniform point(s).")
        pts += _uniform(short, p, log)
    return pts


def sample_positions(n, p, log):
    algo = p["position_algo"]
    if algo == "uniform":     return _uniform(n, p, log)
    if algo == "grid_jitter": return _grid_jitter(n, p, log)
    return _poisson_disk(n, p, log)


def make_fibre(radius, length, centre, axis, sections):
    cyl = trimesh.creation.cylinder(radius=radius, height=length,
                                    sections=sections)
    z_ax = np.array([0.0, 0.0, 1.0])
    axis = axis / np.linalg.norm(axis)
    rot  = trimesh.geometry.align_vectors(z_ax, axis)
    T    = np.eye(4)
    T[:3,:3] = rot[:3,:3]
    T[:3, 3] = centre
    cyl.apply_transform(T)
    return cyl


def clip_segment_to_box(p1, p2, box_min, box_max):
    """
    Clip the line segment (p1 → p2) against the axis-aligned box.
    Returns (q1, q2) — the segment portion inside the box — or None
    if the entire segment lies outside.  Uses the Liang-Barsky
    algorithm, generalised to 3D.
    """
    d = p2 - p1
    t_enter, t_exit = 0.0, 1.0
    for i in range(3):
        if abs(d[i]) < 1e-12:
            # Segment is parallel to the i-axis.  Must already be inside.
            if p1[i] < box_min[i] - 1e-9 or p1[i] > box_max[i] + 1e-9:
                return None
            continue
        inv_d = 1.0 / d[i]
        t1 = (box_min[i] - p1[i]) * inv_d
        t2 = (box_max[i] - p1[i]) * inv_d
        if t1 > t2:
            t1, t2 = t2, t1
        if t1 > t_enter:
            t_enter = t1
        if t2 < t_exit:
            t_exit = t2
        if t_enter > t_exit:
            return None
    if t_exit - t_enter < 1e-9:
        return None
    return p1 + t_enter * d, p1 + t_exit * d


def _clip_and_length(radius, length, centre, axis, sections, box_min, box_max):
    """
    Clip the fibre axis, return (mesh, actual_length_after_clipping) or (None, 0).
    """
    half = length / 2.0
    p1 = centre - half * axis
    p2 = centre + half * axis
    clipped = clip_segment_to_box(p1, p2, box_min, box_max)
    if clipped is None:
        return None, 0.0
    q1, q2 = clipped
    new_len = float(np.linalg.norm(q2 - q1))
    if new_len < 1e-6:
        return None, 0.0
    new_centre = (q1 + q2) / 2.0
    new_axis   = (q2 - q1) / new_len
    return make_fibre(radius, new_len, new_centre, new_axis, sections), new_len


def run_generation(p, log, on_done):
    try:
        _seed_all(p["seed"])
        n      = _compute_number(p)
        radius = p["diameter"] / 2.0

        log("=" * 54)
        log("  TUIASI Fiber Generator")
        log("=" * 54)
        log(f"  Volume     : X {p['x_min']}–{p['x_max']}  "
            f"Y {p['y_min']}–{p['y_max']}  Z {p['z_min']}–{p['z_max']} mm")
        log(f"  Fibres     : {n}   |   Seed : {p['seed']}")
        log(f"  Diameter   : {p['diameter']} mm   |   "
            f"Length : {p['length_mode']}")
        log(f"  Elevation  : {p['elev_min']}°–{p['elev_max']}°   "
            f"Azimuth: {p['azim_min']}°–{p['azim_max']}°")
        log(f"  Algorithm  : {p['position_algo']}   |   "
            f"Min spacing: {p['min_spacing']} mm   |   "
            f"Clip: {p['clip_to_box']}")
        log("=" * 54)

        log("\nGenerating positions …")
        positions = sample_positions(n, p, log)
        actual_n  = len(positions)

        log(f"Building {actual_n} cylinder mesh(es) …")
        box_min = np.array([p["x_min"], p["y_min"], p["z_min"]])
        box_max = np.array([p["x_max"], p["y_max"], p["z_max"]])
        clip = p["clip_to_box"]

        meshes, lengths = [], []
        skipped = 0
        step = max(1, actual_n // 10)
        for i, centre in enumerate(positions):
            length = sample_length(p)
            axis   = sample_direction(p)

            if clip:
                m, actual_len = _clip_and_length(
                    radius, length, centre, axis,
                    p["cyl_sections"], box_min, box_max)
                if m is None:
                    skipped += 1
                    continue
                lengths.append(actual_len)
                meshes.append(m)
            else:
                lengths.append(length)
                meshes.append(make_fibre(radius, length, centre, axis,
                                         p["cyl_sections"]))

            if (i+1) % step == 0 or (i+1) == actual_n:
                log(f"  {i+1}/{actual_n}  ({(i+1)/actual_n*100:.0f}%)")

        if skipped:
            log(f"  [info] {skipped} fibre(s) were entirely outside the box "
                "and skipped.")

        if not meshes:
            raise RuntimeError("No fibres generated — all were outside the box.")

        log("Merging meshes …")
        combined = trimesh.util.concatenate(meshes)

        combined.export(p["output_file"])

        log("")
        log("=" * 54)
        log(f"  Saved  → {p['output_file']}")
        log(f"  Faces  : {len(combined.faces):,}")
        log(f"  Length : min {min(lengths):.1f}  "
            f"max {max(lengths):.1f}  "
            f"mean {sum(lengths)/len(lengths):.1f} mm")
        log("=" * 54)
        log("")
        log("✔  Done!  Import it into the slicer as a Negative Volume.")
        on_done(success=True)
    except Exception as e:
        log(f"\n✘  Error: {e}")
        on_done(success=False)


# ══════════════════════════════════════════════════════════════════════════════
#  GUI                                                                         
# ══════════════════════════════════════════════════════════════════════════════

class App(tk.Tk):

    def _lbl(self, parent, text, row, col, sticky="e",
             padx=(0,6), pady=4, tooltip=None):
        w = ttk.Label(parent, text=text)
        w.grid(row=row, column=col, sticky=sticky, padx=padx, pady=pady)
        if tooltip: tip(w, tooltip)
        return w

    def _spin(self, parent, var, lo, hi, row, col,
              width=10, inc=1.0, tooltip=None):
        w = ttk.Spinbox(parent, textvariable=var,
                        from_=lo, to=hi, increment=inc, width=width)
        w.grid(row=row, column=col, sticky="w", padx=(0,12), pady=4)
        if tooltip: tip(w, tooltip)
        return w

    def _section(self, parent, text, row):
        f = ttk.Frame(parent)
        f.grid(row=row, column=0, columnspan=5,
               sticky="ew", padx=4, pady=(10,2))
        ttk.Separator(f, orient="horizontal").pack(
            side="left", fill="x", expand=True, padx=(0,6))
        ttk.Label(f, text=text, foreground="#555").pack(side="left")
        ttk.Separator(f, orient="horizontal").pack(
            side="left", fill="x", expand=True, padx=(6,0))

    def __init__(self):
        super().__init__()
        self.title("TUIASI Fiber Generator")
        self.resizable(False, False)
        self._logo_ref = None
        self._build_ui()

    def _build_ui(self):
        self._build_header()
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=6)

        t1 = ttk.Frame(nb, padding=10); nb.add(t1, text=" Volume & Count ")
        t2 = ttk.Frame(nb, padding=10); nb.add(t2, text=" Geometry ")
        t3 = ttk.Frame(nb, padding=10); nb.add(t3, text=" Orientation ")
        t4 = ttk.Frame(nb, padding=10); nb.add(t4, text=" Algorithm & Spacing ")
        t5 = ttk.Frame(nb, padding=10); nb.add(t5, text=" Output ")

        self._build_tab_volume(t1)
        self._build_tab_geometry(t2)
        self._build_tab_orientation(t3)
        self._build_tab_algorithm(t4)
        self._build_tab_output(t5)
        self._build_bottom()

    # ── Header with logo on a coloured banner ─────────────────────────────────

    def _build_header(self):
        logo = load_logo_image()
        if logo is None and not UNIVERSITY_NAME and not UNIVERSITY_SUBTITLE:
            return

        bg = HEADER_BG if HEADER_BG else None

        if bg:
            header = tk.Frame(self, bg=bg)
        else:
            header = tk.Frame(self)
        header.pack(fill="x")

        if bg:
            inner = tk.Frame(header, bg=bg)
        else:
            inner = tk.Frame(header)
        inner.pack(pady=12)

        if logo is not None:
            self._logo_ref = logo   # prevent garbage collection!
            if bg:
                tk.Label(inner, image=logo, bg=bg, borderwidth=0).pack()
            else:
                tk.Label(inner, image=logo, borderwidth=0).pack()
            try:
                self.iconphoto(True, logo)
            except Exception:
                pass

        if UNIVERSITY_NAME:
            tk.Label(inner, text=UNIVERSITY_NAME,
                     bg=bg if bg else None,
                     fg=HEADER_FG_TITLE,
                     font=("Segoe UI", 14, "bold")
                     ).pack(pady=(6, 0))

        if UNIVERSITY_SUBTITLE:
            tk.Label(inner, text=UNIVERSITY_SUBTITLE,
                     bg=bg if bg else None,
                     fg=HEADER_FG_SUBTITLE,
                     font=("Segoe UI", 10)
                     ).pack(pady=(2, 0))

    # ── Tab 1 : Volume & Count ────────────────────────────────────────────────

    def _build_tab_volume(self, f):
        self.v_x_min = tk.DoubleVar(value=0.0)
        self.v_x_max = tk.DoubleVar(value=40.0)
        self.v_y_min = tk.DoubleVar(value=0.0)
        self.v_y_max = tk.DoubleVar(value=100.0)
        self.v_z_min = tk.DoubleVar(value=0.0)
        self.v_z_max = tk.DoubleVar(value=38.0)

        ttk.Label(f, text="Hover over any label or field for a detailed description.",
                  foreground="#888", font=("", 8, "italic")
                  ).grid(row=0, column=0, columnspan=5, sticky="w",
                         pady=(0, 6))

        for col, txt in enumerate(["", "Min (mm)", "Max (mm)"]):
            ttk.Label(f, text=txt, font=("",9,"bold")).grid(
                row=1, column=col+1, padx=8, pady=4)

        axis_tips = {"X": TT["volume_x"], "Y": TT["volume_y"], "Z": TT["volume_z"]}
        for row, (name, vmin, vmax) in enumerate([
            ("X axis", self.v_x_min, self.v_x_max),
            ("Y axis", self.v_y_min, self.v_y_max),
            ("Z axis", self.v_z_min, self.v_z_max),
        ], start=2):
            key = name[0]
            self._lbl(f, name, row, 0, tooltip=axis_tips[key])
            self._spin(f, vmin, -9999, 9999, row, 1, tooltip=axis_tips[key])
            self._spin(f, vmax, -9999, 9999, row, 2, tooltip=axis_tips[key])

        self._section(f, "Number of fibres", 5)

        self.v_count_mode = tk.StringVar(value="density")
        self.v_number     = tk.IntVar(value=100)
        self.v_density    = tk.DoubleVar(value=0.001)

        rb_num = ttk.Radiobutton(
            f, text="Exact number of fibres",
            variable=self.v_count_mode, value="number",
            command=self._toggle_count)
        rb_num.grid(row=6, column=0, columnspan=2, sticky="w", pady=(4,0))
        tip(rb_num, TT["count_mode_number"])

        self.w_number = ttk.Spinbox(
            f, textvariable=self.v_number, from_=1, to=99999, width=10)
        self.w_number.grid(row=6, column=2, sticky="w", padx=(0,12), pady=(4,0))
        tip(self.w_number, TT["number"])

        rb_den = ttk.Radiobutton(
            f, text="Calculate from density",
            variable=self.v_count_mode, value="density",
            command=self._toggle_count)
        rb_den.grid(row=7, column=0, columnspan=2, sticky="w", pady=(4,0))
        tip(rb_den, TT["count_mode_density"])

        self.w_density = ttk.Entry(f, textvariable=self.v_density, width=12)
        self.w_density.grid(row=7, column=2, sticky="w", padx=(0,12), pady=(4,0))
        tip(self.w_density, TT["density"])
        ttk.Label(f, text="fibres/mm³", foreground="#666", font=("",8)
                  ).grid(row=7, column=3, sticky="w")

        self._section(f, "Reproducibility", 8)
        self.v_use_seed = tk.BooleanVar(value=True)
        cb_seed = ttk.Checkbutton(
            f, text="Use a fixed seed",
            variable=self.v_use_seed, command=self._toggle_seed)
        cb_seed.grid(row=9, column=0, columnspan=2, sticky="w", pady=4)
        tip(cb_seed, TT["use_seed"])

        self.v_seed = tk.IntVar(value=42)
        self._lbl(f, "Seed value", 10, 0, tooltip=TT["seed"])
        self.w_seed = ttk.Spinbox(
            f, textvariable=self.v_seed, from_=0, to=999999, width=10)
        self.w_seed.grid(row=10, column=1, sticky="w", padx=(0,12), pady=4)
        tip(self.w_seed, TT["seed"])

        self._toggle_count()
        self._toggle_seed()

    def _toggle_count(self):
        if self.v_count_mode.get() == "number":
            self.w_number.config(state="normal")
            self.w_density.config(state="disabled")
        else:
            self.w_number.config(state="disabled")
            self.w_density.config(state="normal")

    def _toggle_seed(self):
        self.w_seed.config(
            state="normal" if self.v_use_seed.get() else "disabled")

    # ── Tab 2 : Geometry ──────────────────────────────────────────────────────

    def _build_tab_geometry(self, f):
        self.v_diameter     = tk.DoubleVar(value=1.0)
        self.v_length_mode  = tk.StringVar(value="gaussian")
        self.v_mean_length  = tk.DoubleVar(value=20.0)
        self.v_sd_length    = tk.DoubleVar(value=8.0)
        self.v_length_min   = tk.DoubleVar(value=5.0)
        self.v_length_max   = tk.DoubleVar(value=35.0)
        self.v_fixed_len    = tk.DoubleVar(value=20.0)
        self.v_cyl_sections = tk.IntVar(value=12)

        self._lbl(f, "Diameter (mm)", 0, 0, tooltip=TT["diameter"])
        self._spin(f, self.v_diameter, 0.01, 999, 0, 1,
                   inc=0.1, tooltip=TT["diameter"])

        self._section(f, "Length distribution", 1)

        mode_desc = {
            "gaussian": "Most fibres near the mean value,\nfewer very short or long ones.",
            "uniform":  "Every length between min and max\nis equally likely.",
            "fixed":    "Every fibre has exactly the\nsame length.",
        }

        self._lbl(f, "Length mode", 2, 0, tooltip=TT["length_mode"])
        cb = ttk.Combobox(f, textvariable=self.v_length_mode, width=12,
                          values=["gaussian","uniform","fixed"],
                          state="readonly")
        cb.grid(row=2, column=1, sticky="w", padx=(0,12), pady=4)
        tip(cb, TT["length_mode"])

        self.lbl_mode_desc = ttk.Label(
            f, text=mode_desc["gaussian"], foreground="#555",
            font=("",8), justify="left")
        self.lbl_mode_desc.grid(row=2, column=2, columnspan=3,
                                sticky="w", padx=4)
        cb.bind("<<ComboboxSelected>>",
                lambda _: self._toggle_length_mode(mode_desc))

        self.frm_gaussian = ttk.Frame(f)
        self.frm_gaussian.grid(row=3, column=0, columnspan=4, sticky="w")
        self._lbl(self.frm_gaussian, "Mean length (mm)", 0, 0,
                  tooltip=TT["mean_length"])
        self._spin(self.frm_gaussian, self.v_mean_length, 0.1, 9999, 0, 1,
                   inc=1.0, tooltip=TT["mean_length"])
        self._lbl(self.frm_gaussian, "Std deviation (mm)", 1, 0,
                  tooltip=TT["sd_length"])
        self._spin(self.frm_gaussian, self.v_sd_length, 0.0, 9999, 1, 1,
                   inc=0.5, tooltip=TT["sd_length"])

        self.frm_uniform = ttk.Frame(f)
        self.frm_uniform.grid(row=3, column=0, columnspan=4, sticky="w")
        self._lbl(self.frm_uniform, "Min length (mm)", 0, 0,
                  tooltip=TT["length_min"])
        self._spin(self.frm_uniform, self.v_length_min, 0.1, 9999, 0, 1,
                   inc=1.0, tooltip=TT["length_min"])
        self._lbl(self.frm_uniform, "Max length (mm)", 1, 0,
                  tooltip=TT["length_max"])
        self._spin(self.frm_uniform, self.v_length_max, 0.1, 9999, 1, 1,
                   inc=1.0, tooltip=TT["length_max"])

        self.frm_fixed = ttk.Frame(f)
        self.frm_fixed.grid(row=3, column=0, columnspan=4, sticky="w")
        self._lbl(self.frm_fixed, "Fixed length (mm)", 0, 0,
                  tooltip=TT["fixed_length"])
        self._spin(self.frm_fixed, self.v_fixed_len, 0.1, 9999, 0, 1,
                   inc=1.0, tooltip=TT["fixed_length"])

        self._section(f, "Mesh quality", 4)
        self._lbl(f, "Cylinder faces", 5, 0, tooltip=TT["cyl_sections"])
        self._spin(f, self.v_cyl_sections, 4, 64, 5, 1,
                   inc=4, tooltip=TT["cyl_sections"])
        ttk.Label(f, text="(higher = rounder, but larger STL file)",
                  foreground="#666", font=("",8)).grid(
            row=5, column=2, sticky="w")

        self._toggle_length_mode(mode_desc)

    def _toggle_length_mode(self, desc):
        mode = self.v_length_mode.get()
        self.lbl_mode_desc.config(text=desc.get(mode, ""))
        for frm in (self.frm_gaussian, self.frm_uniform, self.frm_fixed):
            frm.grid_remove()
        {"gaussian": self.frm_gaussian,
         "uniform":  self.frm_uniform,
         "fixed":    self.frm_fixed}[mode].grid()

    # ── Tab 3 : Orientation ───────────────────────────────────────────────────

    def _build_tab_orientation(self, f):
        self.v_elev_min = tk.DoubleVar(value=0.0)
        self.v_elev_max = tk.DoubleVar(value=90.0)
        self.v_azim_min = tk.DoubleVar(value=0.0)
        self.v_azim_max = tk.DoubleVar(value=360.0)

        ttk.Label(
            f,
            text=("Elevation = angle between the fibre and the flat XY plane.\n"
                  "   0°  → fibre lies completely horizontal.\n"
                  "   90° → fibre stands straight up (vertical).\n\n"
                  "Azimuth = compass direction of the fibre in the XY plane.\n"
                  "   0° = along X axis   |   90° = along Y axis"),
            foreground="#555", justify="left", font=("",9)
        ).grid(row=0, column=0, columnspan=5, sticky="w", pady=(0,10))

        self._section(f, "Elevation  (angle from the horizontal XY plane)", 1)
        for col, txt in enumerate(["", "Min (°)", "Max (°)"]):
            ttk.Label(f, text=txt, font=("",9,"bold")).grid(
                row=2, column=col+1, padx=8)

        self._lbl(f, "Elevation range", 3, 0, tooltip=TT["elev_range"])
        self._spin(f, self.v_elev_min, 0, 90, 3, 1, inc=5.0,
                   tooltip=TT["elev_min"])
        self._spin(f, self.v_elev_max, 0, 90, 3, 2, inc=5.0,
                   tooltip=TT["elev_max"])

        self._section(f, "Elevation presets", 4)
        for i, (lbl, lo, hi) in enumerate([
            ("Fully random",     0,  90),
            ("Mostly flat",      0,  15),
            ("Mostly vertical", 75,  90),
            ("45° diagonal",    40,  50),
        ]):
            ttk.Button(
                f, text=lbl,
                command=lambda a=lo, b=hi: (
                    self.v_elev_min.set(a), self.v_elev_max.set(b))
            ).grid(row=5, column=i, padx=4, pady=4, sticky="ew")

        self._section(f, "Azimuth  (compass direction in the XY plane)", 6)
        for col, txt in enumerate(["", "Min (°)", "Max (°)"]):
            ttk.Label(f, text=txt, font=("",9,"bold")).grid(
                row=7, column=col+1, padx=8)

        self._lbl(f, "Azimuth range", 8, 0, tooltip=TT["azim_range"])
        self._spin(f, self.v_azim_min, 0, 360, 8, 1, inc=15.0,
                   tooltip=TT["azim_min"])
        self._spin(f, self.v_azim_max, 0, 360, 8, 2, inc=15.0,
                   tooltip=TT["azim_max"])

        for i, (lbl, lo, hi) in enumerate([
            ("All directions", 0, 360),
            ("Along X axis",   0,  10),
            ("Along Y axis",  80, 100),
        ]):
            ttk.Button(
                f, text=lbl,
                command=lambda a=lo, b=hi: (
                    self.v_azim_min.set(a), self.v_azim_max.set(b))
            ).grid(row=9, column=i, padx=4, pady=4, sticky="ew")

    # ── Tab 4 : Algorithm & Spacing ───────────────────────────────────────────

    def _build_tab_algorithm(self, f):
        self.v_algo    = tk.StringVar(value="uniform")
        self.v_jitter  = tk.DoubleVar(value=0.8)
        self.v_spacing = tk.DoubleVar(value=0.0)
        self.v_clip    = tk.BooleanVar(value=True)

        algo_desc = {
            "uniform":
                "Every point in the volume has an equal chance of being\n"
                "chosen. Fast, natural-looking randomness.",
            "grid_jitter":
                "Regular 3D grid with each point randomly shifted.\n"
                "Guarantees even coverage with no empty regions.",
            "poisson_disk":
                "Every centre is at least 'Min spacing' mm from all\n"
                "others. Most physically realistic, slower.",
        }

        self._section(f, "Position algorithm", 0)
        self._lbl(f, "Algorithm", 1, 0, tooltip=TT["algo"])
        cb = ttk.Combobox(
            f, textvariable=self.v_algo, width=14,
            values=list(algo_desc.keys()), state="readonly")
        cb.grid(row=1, column=1, sticky="w", padx=(0,12), pady=4)
        tip(cb, TT["algo"])

        self.lbl_algo_desc = ttk.Label(
            f, text=algo_desc["uniform"], foreground="#555",
            font=("",8), justify="left", wraplength=380)
        self.lbl_algo_desc.grid(row=1, column=2, columnspan=3, sticky="w")
        cb.bind("<<ComboboxSelected>>",
                lambda _: self._toggle_algo(algo_desc))

        self._section(f, "Spacing between fibres  (applies to all algorithms)", 2)
        self._lbl(f, "Minimum spacing (mm)", 3, 0, tooltip=TT["min_spacing"])
        self.w_spacing = ttk.Spinbox(
            f, textvariable=self.v_spacing,
            from_=0.0, to=999, increment=0.5, width=10)
        self.w_spacing.grid(row=3, column=1, sticky="w", padx=(0,12), pady=4)
        tip(self.w_spacing, TT["min_spacing"])
        ttk.Label(f, text="(0 = no constraint; larger = more spread out)",
                  foreground="#666", font=("",8)
                  ).grid(row=3, column=2, columnspan=3, sticky="w")

        self._section(f, "Algorithm-specific settings", 4)
        self._lbl(f, "Jitter factor  (grid_jitter only)", 5, 0,
                  tooltip=TT["jitter"])
        self.w_jitter = ttk.Spinbox(
            f, textvariable=self.v_jitter,
            from_=0.0, to=1.0, increment=0.1, width=10)
        self.w_jitter.grid(row=5, column=1, sticky="w", padx=(0,12), pady=4)
        tip(self.w_jitter, TT["jitter"])
        ttk.Label(f, text="(0 = perfect grid, 1 = fully random)",
                  foreground="#666", font=("",8)
                  ).grid(row=5, column=2, columnspan=3, sticky="w")

        self._section(f, "Boundary clipping", 6)
        cb_clip = ttk.Checkbutton(
            f, text="Clip fibres to box  "
                   "(trim any part that sticks outside the volume)",
            variable=self.v_clip)
        cb_clip.grid(row=7, column=0, columnspan=5, sticky="w", pady=4)
        tip(cb_clip, TT["clip"])

        self._toggle_algo(algo_desc)

    def _toggle_algo(self, desc):
        algo = self.v_algo.get()
        self.lbl_algo_desc.config(text=desc.get(algo, ""))
        self.w_jitter.config(
            state="normal" if algo == "grid_jitter" else "disabled")

    # ── Tab 5 : Output ────────────────────────────────────────────────────────

    def _build_tab_output(self, f):
        self.v_output = tk.StringVar(value="fibres.stl")

        self._lbl(f, "Output file", 0, 0, tooltip=TT["output"])
        ttk.Entry(f, textvariable=self.v_output, width=36).grid(
            row=0, column=1, sticky="w", padx=(0,6), pady=4)
        ttk.Button(f, text="Browse …",
                   command=self._browse_output).grid(row=0, column=2, pady=4)

        ttk.Label(
            f,
            text=("The file is saved at the location shown above.\n\n"
                  "How to use it in your slicer:\n"
                  "  1. Add your main body STL to the build plate.\n"
                  "  2. Right-click the body → Add Part → Negative Volume.\n"
                  "  3. Select the STL file saved above.\n"
                  "  4. Slice — the slicer subtracts the fibres automatically.\n\n"
                  "Tip: if the fibres appear misaligned, make sure the origin (0,0,0)\n"
                  "of your body matches the Min values you set in the Volume tab."),
            justify="left", foreground="#555"
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=12)

    def _browse_output(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".stl",
            filetypes=[("STL files","*.stl"),("All files","*.*")],
            initialfile="fibres.stl",
        )
        if path:
            self.v_output.set(path)

    # ── Bottom bar ────────────────────────────────────────────────────────────

    def _build_bottom(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=12, pady=(0,6))

        self.btn_generate = ttk.Button(
            bar, text="⚙  Generate Fibres",
            command=self._start_generation)
        self.btn_generate.pack(side="left", padx=(0,8))
        tip(self.btn_generate, TT["generate"])

        ttk.Button(bar, text="Clear log",
                   command=self._clear_log).pack(side="left")

        log_frame = ttk.LabelFrame(self, text=" Progress log ")
        log_frame.pack(fill="both", expand=True, padx=12, pady=(0,10))

        self.log_text = tk.Text(
            log_frame, height=12, state="disabled",
            font=("Courier",9), wrap="word",
            bg="#1e1e1e", fg="#d4d4d4", insertbackground="white")
        sb = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log_text.pack(fill="both", expand=True, padx=2, pady=2)

    def _log(self, text):
        def _append():
            self.log_text.config(state="normal")
            self.log_text.insert("end", text + "\n")
            self.log_text.see("end")
            self.log_text.config(state="disabled")
        self.after(0, _append)

    def _clear_log(self):
        self.log_text.config(state="normal")
        self.log_text.delete("1.0","end")
        self.log_text.config(state="disabled")

    # ── Generate ──────────────────────────────────────────────────────────────

    def _collect_params(self):
        return {
            "seed":          (self.v_seed.get()
                              if self.v_use_seed.get() else None),
            "x_min":         self.v_x_min.get(),
            "x_max":         self.v_x_max.get(),
            "y_min":         self.v_y_min.get(),
            "y_max":         self.v_y_max.get(),
            "z_min":         self.v_z_min.get(),
            "z_max":         self.v_z_max.get(),
            "count_mode":    self.v_count_mode.get(),
            "number":        self.v_number.get(),
            "density":       self.v_density.get(),
            "diameter":      self.v_diameter.get(),
            "length_mode":   self.v_length_mode.get(),
            "mean_length":   self.v_mean_length.get(),
            "sd_length":     self.v_sd_length.get(),
            "length_min":    self.v_length_min.get(),
            "length_max":    self.v_length_max.get(),
            "fixed_length":  self.v_fixed_len.get(),
            "elev_min":      self.v_elev_min.get(),
            "elev_max":      self.v_elev_max.get(),
            "azim_min":      self.v_azim_min.get(),
            "azim_max":      self.v_azim_max.get(),
            "position_algo": self.v_algo.get(),
            "jitter_factor": self.v_jitter.get(),
            "min_spacing":   self.v_spacing.get(),
            "clip_to_box":   self.v_clip.get(),
            "output_file":   self.v_output.get(),
            "cyl_sections":  self.v_cyl_sections.get(),
        }

    def _start_generation(self):
        p = self._collect_params()
        for axis in [("x","X"),("y","Y"),("z","Z")]:
            if p[f"{axis[0]}_min"] >= p[f"{axis[0]}_max"]:
                messagebox.showerror(
                    "Invalid volume",
                    f"{axis[1]} Min must be less than {axis[1]} Max.")
                return
        if p["elev_min"] > p["elev_max"]:
            messagebox.showerror("Invalid angles",
                                 "Elevation Min must be ≤ Elevation Max.")
            return
        if p["length_mode"] == "uniform" and p["length_min"] > p["length_max"]:
            messagebox.showerror("Invalid length range",
                                 "Length Min must be ≤ Length Max.")
            return
        if not p["output_file"].strip():
            messagebox.showerror("No output file",
                                 "Please specify an output file name.")
            return

        self.btn_generate.config(state="disabled", text="⏳  Generating …")
        self._clear_log()

        def on_done(success):
            self.after(0, lambda: self.btn_generate.config(
                state="normal", text="⚙  Generate Fibres"))
            if success:
                self.after(0, lambda: messagebox.showinfo(
                    "Done!",
                    f"Fibres saved to:\n{p['output_file']}\n\n"
                    "Import it into the slicer as a Negative Volume."))

        threading.Thread(
            target=run_generation,
            args=(p, self._log, on_done),
            daemon=True,
        ).start()


# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    App().mainloop()
