#!/usr/bin/env python3
"""
Preview/visualize a .thr file to see what it will look like on the Oasis sand table.

Usage:
    python preview_thr.py pattern.thr
    python preview_thr.py pattern.thr --save preview.png
"""

import argparse
import math
import sys
from pathlib import Path


def load_thr(thr_path: str) -> list[tuple[float, float]]:
    """Load a .thr file and return list of (theta, rho) tuples."""
    points = []
    with open(thr_path) as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 2:
                print(f"Warning: Skipping malformed line {line_num}: {line}")
                continue
            try:
                theta, rho = float(parts[0]), float(parts[1])
                points.append((theta, rho))
            except ValueError:
                print(f"Warning: Skipping non-numeric line {line_num}: {line}")
    return points


def preview(thr_path: str, save_path: str | None = None) -> None:
    """Render a visual preview of a THR pattern."""
    import matplotlib.pyplot as plt

    points = load_thr(thr_path)
    if not points:
        print("No points found in file.")
        return

    print(f"Loaded {len(points)} points from {thr_path}")

    thetas = [p[0] for p in points]
    rhos = [p[1] for p in points]

    # Stats
    print(f"  Theta range: {min(thetas):.2f} to {max(thetas):.2f} radians")
    print(f"  Rho range:   {min(rhos):.4f} to {max(rhos):.4f}")
    print(f"  Total revolutions: {(max(thetas) - min(thetas)) / (2 * math.pi):.1f}")

    # Convert to Cartesian for display
    xs = [r * math.cos(t) for t, r in points]
    ys = [r * math.sin(t) for t, r in points]

    fig, ax = plt.subplots(figsize=(8, 8))

    # Sand-colored background
    ax.set_facecolor("#F5DEB3")

    # Table boundary
    circle = plt.Circle((0, 0), 1.0, fill=False, color="#D2B48C", linewidth=3)
    ax.add_patch(circle)

    # Draw the path
    ax.plot(xs, ys, "-", color="#8B4513", linewidth=0.4, alpha=0.85)

    # Mark start and end
    if points:
        sx, sy = rhos[0] * math.cos(thetas[0]), rhos[0] * math.sin(thetas[0])
        ex, ey = rhos[-1] * math.cos(thetas[-1]), rhos[-1] * math.sin(thetas[-1])
        ax.plot(sx, sy, "go", markersize=8, label="Start", zorder=5)
        ax.plot(ex, ey, "ro", markersize=8, label="End", zorder=5)
        ax.legend(loc="upper right")

    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-1.15, 1.15)
    ax.set_aspect("equal")
    ax.set_title(f"Oasis Pattern: {Path(thr_path).stem}")

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, facecolor="white")
        print(f"Preview saved to {save_path}")
    else:
        save_default = Path(thr_path).stem + "_preview.png"
        plt.savefig(save_default, dpi=150, facecolor="white")
        print(f"Preview saved to {save_default}")

    plt.show()


def main():
    parser = argparse.ArgumentParser(description="Preview a .thr pattern file for Oasis sand tables")
    parser.add_argument("thr_file", help="Path to .thr file")
    parser.add_argument("--save", help="Save preview image to this path")
    args = parser.parse_args()
    preview(args.thr_file, args.save)


if __name__ == "__main__":
    main()
