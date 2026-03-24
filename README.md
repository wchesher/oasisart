# OasisArt - Image to THR Converter for Oasis Sand Tables

Convert any image into a `.thr` (Theta-Rho) pattern file compatible with **Oasis** sand tables (Mini, Side Table, Coffee Table) by Grounded Labs.

## What is THR format?

The Oasis sand table draws patterns using a steel ball rolling through sand, guided by a magnet. Patterns are defined in **polar coordinates**:

- **Theta** - angle in radians (cumulative; values beyond 2π create spirals)
- **Rho** - normalized distance from center (0.0 = center, 1.0 = edge)

Each line in a `.thr` file contains a `theta rho` pair. The ball traces a path through these points sequentially.

## Setup

```bash
pip install -r requirements.txt
```

## Usage

### Convert an image to THR

```bash
# Basic conversion
python image_to_thr.py photo.png

# Custom output path and high detail
python image_to_thr.py logo.jpg -o my_pattern.thr --detail high

# Preview what it will look like on the table
python image_to_thr.py drawing.png --preview

# Fine-tune the conversion
python image_to_thr.py art.png --detail high --tolerance 0.002 --margin 0.03
```

### Preview an existing THR file

```bash
python preview_thr.py my_pattern.thr
python preview_thr.py my_pattern.thr --save output.png
```

## Options

| Option | Default | Description |
|--------|---------|-------------|
| `-o, --output` | `<input>.thr` | Output file path |
| `-d, --detail` | `medium` | Edge detection: `low`, `medium`, `high` |
| `-t, --tolerance` | `0.005` | Point simplification (lower = more detail) |
| `--margin` | `0.05` | Edge margin (fraction of radius) |
| `--max-size` | `800` | Max image dimension for processing |
| `--preview` | off | Show matplotlib preview |
| `--no-simplify` | off | Keep all points (larger file) |

## Tips for Best Results

- **High-contrast images** with clear outlines work best
- **Simple logos and line art** produce the cleanest sand patterns
- **Photographs** work but may be very detailed - use `--detail low`
- Lower `--tolerance` preserves more detail but increases draw time
- The image is mapped into a circle (inscribed), so square images may lose corners

## Uploading to Your Oasis Table

1. Generate your `.thr` file using this tool
2. Go to [app.grounded.so](https://app.grounded.so) or use the Oasis mobile app
3. Upload the `.thr` file as a custom track
4. Connect to your table and add the track to the queue

## How It Works

1. **Load** - Reads the image and converts to grayscale
2. **Edge Detection** - Applies Canny edge detection to find outlines
3. **Contour Tracing** - Extracts and orders contours for efficient drawing
4. **Polar Conversion** - Maps Cartesian (x,y) to polar (theta, rho) coordinates
5. **Simplification** - Reduces point count while preserving shape
6. **Output** - Writes the `.thr` file ready for the Oasis table
