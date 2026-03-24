#!/usr/bin/env python3
"""
Convert images (PNG, JPG, etc.) to THR (Theta-Rho) format for Oasis sand tables.

THR format: Each line contains "theta rho" where:
  - theta = angle in radians (cumulative, can exceed 2*pi for spirals)
  - rho = normalized distance from center (0.0 = center, 1.0 = edge)

The Oasis table ball travels between consecutive points along curved polar paths.

Usage:
    python image_to_thr.py input.png -o output.thr
    python image_to_thr.py input.jpg --detail high --preview
"""

import argparse
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def load_and_preprocess(image_path: str, max_size: int = 800) -> np.ndarray:
    """Load image, convert to grayscale, and resize if needed."""
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Could not load image: {image_path}")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Resize large images to keep processing reasonable
    h, w = gray.shape
    if max(h, w) > max_size:
        scale = max_size / max(h, w)
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    return gray


def extract_edges(gray: np.ndarray, detail: str = "medium") -> np.ndarray:
    """Extract edges using Canny edge detection with adjustable detail level."""
    thresholds = {
        "low": (100, 200),
        "medium": (50, 150),
        "high": (30, 100),
    }
    low, high = thresholds.get(detail, thresholds["medium"])

    # Apply Gaussian blur to reduce noise
    blurred = cv2.GaussianBlur(gray, (5, 5), 1.0)
    edges = cv2.Canny(blurred, low, high)
    return edges


def find_and_order_contours(edges: np.ndarray) -> list[np.ndarray]:
    """Find contours and order them for efficient drawing (minimize ball travel)."""
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)

    # Filter out very small contours (noise)
    min_length = 10
    contours = [c for c in contours if len(c) >= min_length]

    if not contours:
        return []

    # Sort contours by size (largest first) for better visual impact
    contours = sorted(contours, key=lambda c: len(c), reverse=True)

    # Greedy nearest-neighbor ordering to minimize travel between contours
    ordered = [contours[0]]
    remaining = list(contours[1:])

    while remaining:
        last_point = ordered[-1][-1][0]
        best_idx = 0
        best_dist = float("inf")

        for i, contour in enumerate(remaining):
            # Check distance to both start and end of each contour
            start_dist = np.linalg.norm(contour[0][0] - last_point)
            end_dist = np.linalg.norm(contour[-1][0] - last_point)

            if start_dist < best_dist:
                best_dist = start_dist
                best_idx = i
            if end_dist < best_dist:
                best_dist = end_dist
                best_idx = i

        # If end is closer, reverse the contour
        chosen = remaining.pop(best_idx)
        start_dist = np.linalg.norm(chosen[0][0] - last_point)
        end_dist = np.linalg.norm(chosen[-1][0] - last_point)
        if end_dist < start_dist:
            chosen = chosen[::-1]

        ordered.append(chosen)

    return ordered


def cartesian_to_polar(
    contours: list[np.ndarray],
    img_shape: tuple[int, int],
    margin: float = 0.05,
) -> list[tuple[float, float]]:
    """
    Convert Cartesian contour points to polar (theta, rho) coordinates.

    Maps the image into a circular area:
    - Image center → polar origin (rho=0)
    - Image edges → rho approaching 1.0
    - margin: fraction of radius to keep clear at the edge (prevents ball hitting rim)
    """
    h, w = img_shape
    cx, cy = w / 2.0, h / 2.0
    max_radius = min(cx, cy)  # inscribed circle
    usable_radius = max_radius * (1.0 - margin)

    points = []
    prev_theta = None

    for contour in contours:
        for pt in contour:
            x, y = pt[0]
            dx = x - cx
            dy = -(y - cy)  # flip y (image y is inverted)

            rho = math.sqrt(dx * dx + dy * dy) / usable_radius
            if rho > 1.0:
                rho = 1.0  # clamp to edge
            if rho < 0.001:
                rho = 0.001  # avoid exact center

            theta = math.atan2(dy, dx)

            # Make theta cumulative to avoid sharp jumps
            if prev_theta is not None:
                diff = theta - prev_theta
                # Normalize to [-pi, pi]
                while diff > math.pi:
                    diff -= 2 * math.pi
                while diff < -math.pi:
                    diff += 2 * math.pi
                theta = prev_theta + diff

            points.append((theta, rho))
            prev_theta = theta

    return points


def simplify_points(
    points: list[tuple[float, float]], tolerance: float = 0.005
) -> list[tuple[float, float]]:
    """
    Reduce point count using Ramer-Douglas-Peucker-like simplification in polar space.
    This keeps the pattern looking good while reducing file size and draw time.
    """
    if len(points) <= 2:
        return points

    # Convert to numpy for easier processing
    arr = np.array(points)

    # Simple distance-based decimation: keep points that differ enough from previous
    simplified = [points[0]]
    for i in range(1, len(points)):
        dt = abs(points[i][0] - simplified[-1][0])
        dr = abs(points[i][1] - simplified[-1][1])
        if dt > tolerance or dr > tolerance:
            simplified.append(points[i])

    # Always include the last point
    if simplified[-1] != points[-1]:
        simplified.append(points[-1])

    return simplified


def add_spiral_transitions(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """
    Add spiral-in at start and spiral-out at end so the pattern begins and ends
    at rho=0 (center), which is required by the Oasis table format.
    Also generates smooth transitions between disconnected contours.
    """
    if not points:
        return [(0.0, 0.0)]

    result = []

    # Spiral out from center to first point
    first_theta, first_rho = points[0]
    num_lead_in = max(20, int(first_rho * 100))
    for i in range(num_lead_in):
        t = i / num_lead_in
        result.append((first_theta * t, first_rho * t))

    # Add all pattern points
    result.extend(points)

    # Spiral back to center from last point
    last_theta, last_rho = points[-1]
    num_lead_out = max(20, int(last_rho * 100))
    for i in range(1, num_lead_out + 1):
        t = i / num_lead_out
        result.append((last_theta + t * math.pi, last_rho * (1.0 - t)))

    return result


def write_thr(points: list[tuple[float, float]], output_path: str) -> None:
    """Write points to a .thr file."""
    with open(output_path, "w") as f:
        for theta, rho in points:
            f.write(f"{theta:.6f} {rho:.6f}\n")


def preview_thr(points: list[tuple[float, float]], title: str = "THR Preview") -> None:
    """Show a matplotlib preview of what the pattern will look like on the table."""
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    # Polar plot (how it looks on the table)
    thetas = [p[0] for p in points]
    rhos = [p[1] for p in points]

    xs = [r * math.cos(t) for t, r in points]
    ys = [r * math.sin(t) for t, r in points]

    # Draw table boundary
    circle = plt.Circle((0, 0), 1.0, fill=False, color="tan", linewidth=2)
    ax1.add_patch(circle)
    ax1.plot(xs, ys, "-", color="sienna", linewidth=0.5, alpha=0.8)
    ax1.set_xlim(-1.15, 1.15)
    ax1.set_ylim(-1.15, 1.15)
    ax1.set_aspect("equal")
    ax1.set_title(f"{title} - Table View")
    ax1.set_facecolor("wheat")

    # Theta-Rho plot (the raw data)
    ax2.plot(thetas, rhos, "-", linewidth=0.5, alpha=0.8)
    ax2.set_xlabel("Theta (radians)")
    ax2.set_ylabel("Rho (0-1)")
    ax2.set_title(f"{title} - Theta/Rho Plot")
    ax2.set_ylim(0, 1.05)

    plt.tight_layout()
    plt.savefig(Path(title).stem + "_preview.png", dpi=150)
    print(f"Preview saved to {Path(title).stem}_preview.png")
    plt.show()


def convert_image_to_thr(
    image_path: str,
    output_path: str | None = None,
    detail: str = "medium",
    simplify: bool = True,
    tolerance: float = 0.005,
    margin: float = 0.05,
    max_size: int = 800,
    preview: bool = False,
) -> str:
    """
    Main conversion pipeline: image → edges → contours → polar → THR file.

    Args:
        image_path: Path to input image (PNG, JPG, BMP, etc.)
        output_path: Path for output .thr file (default: same name with .thr extension)
        detail: Edge detection detail level ("low", "medium", "high")
        simplify: Whether to simplify/reduce point count
        tolerance: Simplification tolerance (lower = more detail, more points)
        margin: Edge margin as fraction of radius (0.05 = 5%)
        max_size: Maximum image dimension for processing
        preview: Whether to show a matplotlib preview

    Returns:
        Path to the generated .thr file
    """
    if output_path is None:
        output_path = str(Path(image_path).with_suffix(".thr"))

    print(f"Loading image: {image_path}")
    gray = load_and_preprocess(image_path, max_size)
    print(f"  Image size: {gray.shape[1]}x{gray.shape[0]}")

    print(f"Detecting edges (detail={detail})...")
    edges = extract_edges(gray, detail)
    edge_count = np.count_nonzero(edges)
    print(f"  Found {edge_count} edge pixels")

    print("Tracing and ordering contours...")
    contours = find_and_order_contours(edges)
    total_points = sum(len(c) for c in contours)
    print(f"  Found {len(contours)} contours with {total_points} total points")

    if not contours:
        print("WARNING: No contours found. Try increasing detail level or using a different image.")
        write_thr([], output_path)
        return output_path

    print("Converting to polar coordinates...")
    points = cartesian_to_polar(contours, gray.shape, margin)

    if simplify:
        before = len(points)
        points = simplify_points(points, tolerance)
        print(f"  Simplified: {before} → {len(points)} points ({100*len(points)/before:.1f}%)")

    print("Adding spiral lead-in/lead-out (start/end at center)...")
    points = add_spiral_transitions(points)

    print(f"Writing THR file: {output_path}")
    write_thr(points, output_path)
    print(f"  Done! {len(points)} points written.")

    if preview:
        preview_thr(points, Path(image_path).stem)

    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Convert images to THR format for Oasis sand tables",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python image_to_thr.py photo.png
  python image_to_thr.py logo.jpg -o my_pattern.thr --detail high
  python image_to_thr.py drawing.png --preview --detail high --tolerance 0.002

Detail levels:
  low    - Fewer edges, simpler patterns, faster drawing
  medium - Balanced (default)
  high   - More edges, finer detail, slower drawing

Tips:
  - High-contrast images with clear outlines work best
  - Simple logos and line art produce the cleanest results
  - Use --preview to see what the pattern will look like
  - Lower --tolerance values keep more detail but increase draw time
  - Upload the .thr file via the Oasis app (app.grounded.so)
        """,
    )
    parser.add_argument("image", help="Input image path (PNG, JPG, BMP, etc.)")
    parser.add_argument("-o", "--output", help="Output .thr file path (default: <input>.thr)")
    parser.add_argument(
        "-d",
        "--detail",
        choices=["low", "medium", "high"],
        default="medium",
        help="Edge detection detail level (default: medium)",
    )
    parser.add_argument(
        "--no-simplify",
        action="store_true",
        help="Disable point simplification (keeps all points)",
    )
    parser.add_argument(
        "-t",
        "--tolerance",
        type=float,
        default=0.005,
        help="Simplification tolerance, lower=more detail (default: 0.005)",
    )
    parser.add_argument(
        "--margin",
        type=float,
        default=0.05,
        help="Edge margin as fraction of radius (default: 0.05)",
    )
    parser.add_argument(
        "--max-size",
        type=int,
        default=800,
        help="Max image dimension for processing (default: 800)",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Show a matplotlib preview of the pattern",
    )

    args = parser.parse_args()

    convert_image_to_thr(
        image_path=args.image,
        output_path=args.output,
        detail=args.detail,
        simplify=not args.no_simplify,
        tolerance=args.tolerance,
        margin=args.margin,
        max_size=args.max_size,
        preview=args.preview,
    )


if __name__ == "__main__":
    main()
