#!/usr/bin/env python3
"""
polar_squash.py — remap angular extent of SVG artwork.

This script takes two pre-split SVG halves and compresses each using polar
coordinate transformation to create a "pizza slice removed" effect.

Example:
    # Remove a 60° slice from a circle (360° → 300°)
    python polar_squash.py radioactive_left.svg radioactive_right.svg --remove 60
    
    # This creates radioactive_left_compressed.svg and radioactive_right_compressed.svg
    # Each hemisphere goes from 180° to 150°
"""

import math
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
from svgpathtools import svg2paths, wsvg, Path as SvgPath


def get_svg_info(input_path):
    """Extract center point and dimensions from SVG."""
    tree = ET.parse(input_path)
    root = tree.getroot()
    
    # Get viewBox or width/height
    viewbox = root.get('viewBox')
    if viewbox:
        vb = [float(x) for x in viewbox.split()]
        x, y, width, height = vb[0], vb[1], vb[2], vb[3]
        center_x = x + width / 2
        center_y = y + height / 2
    else:
        # Fallback to width/height attributes
        width = float(root.get('width', 100))
        height = float(root.get('height', 100))
        center_x = width / 2
        center_y = height / 2
    
    return center_x, center_y, width, height


def polar_remap(x, y, center_x, center_y, from_angle_deg=180.0, to_angle_deg=120.0, offset_angle_deg=0.0):
    """
    Map coordinates from 'from_angle' to 'to_angle' proportionally around a center point.
    
    Args:
        x, y: Original coordinates
        center_x, center_y: Center of rotation
        from_angle_deg: Original angular extent (e.g., 180 for semicircle)
        to_angle_deg: Target angular extent (e.g., 120 for compressed wedge)
        offset_angle_deg: Angular offset to apply (for rotating the transformation)
    
    Returns:
        Tuple of (x_new, y_new) transformed coordinates
    """
    # Translate to origin
    x_rel = x - center_x
    y_rel = y - center_y
    
    # Convert to radians
    from_angle = math.radians(from_angle_deg)
    to_angle = math.radians(to_angle_deg)
    offset_angle = math.radians(offset_angle_deg)
    
    # Cartesian -> Polar
    r = math.hypot(x_rel, y_rel)
    theta = math.atan2(y_rel, x_rel)
    
    # Apply offset, scale, and reverse offset
    theta_adjusted = theta - offset_angle
    theta_new = theta_adjusted * (to_angle / from_angle) + offset_angle
    
    # Polar -> Cartesian
    x_new = r * math.cos(theta_new) + center_x
    y_new = r * math.sin(theta_new) + center_y
    
    return x_new, y_new


def transform_point(pt, center_x, center_y, from_angle, to_angle, offset_angle):
    """Transform a complex point (as used by svgpathtools)."""
    x, y = pt.real, pt.imag
    x_new, y_new = polar_remap(x, y, center_x, center_y, from_angle, to_angle, offset_angle)
    return complex(x_new, y_new)


def transform_svg_half(input_path, output_path, from_angle, to_angle, offset_angle, half_name, center_x_override=None, center_y_override=None):
    """
    Transform a single SVG half (pre-split) using polar coordinate compression.
    
    Args:
        input_path: Path to input SVG file
        output_path: Path to output SVG file
        from_angle: Original angular extent (180 for hemisphere)
        to_angle: Target angular extent
        offset_angle: Angular offset (180 for left, 0 for right)
        half_name: 'left' or 'right' for logging
        center_x_override: Override center X (for split SVGs with different viewBoxes)
        center_y_override: Override center Y
    """
    # Load SVG
    paths, attrs = svg2paths(input_path)
    center_x, center_y, width, height = get_svg_info(input_path)
    
    # Use overrides if provided (for split SVGs that don't share the original center)
    if center_x_override is not None:
        center_x = center_x_override
    if center_y_override is not None:
        center_y = center_y_override
    
    print(f"\n{half_name.upper()} HALF:")
    print(f"  📐 Center: ({center_x:.1f}, {center_y:.1f})")
    print(f"  📏 Dimensions: {width:.1f} × {height:.1f}")
    print(f"  🔄 Transforming: {from_angle}° → {to_angle:.1f}° (offset: {offset_angle}°)")
    print(f"  📊 Found {len(paths)} paths")
    
    # Transform all paths
    transformed_paths = []
    for path in paths:
        new_segments = []
        for seg in path:
            # Copy segment
            seg_new = seg.__class__.__new__(seg.__class__)
            seg_new.__dict__.update(seg.__dict__)
            
            # Transform all coordinate points
            seg_new.start = transform_point(seg.start, center_x, center_y, from_angle, to_angle, offset_angle)
            seg_new.end = transform_point(seg.end, center_x, center_y, from_angle, to_angle, offset_angle)
            
            # Handle control points for Bezier curves
            if hasattr(seg, 'control1') and seg.control1 is not None:
                seg_new.control1 = transform_point(seg.control1, center_x, center_y, from_angle, to_angle, offset_angle)
            if hasattr(seg, 'control2') and seg.control2 is not None:
                seg_new.control2 = transform_point(seg.control2, center_x, center_y, from_angle, to_angle, offset_angle)
            if hasattr(seg, 'control') and seg.control is not None:
                seg_new.control = transform_point(seg.control, center_x, center_y, from_angle, to_angle, offset_angle)
            
            new_segments.append(seg_new)
        transformed_paths.append(SvgPath(*new_segments))
    
    # Write output file
    wsvg(transformed_paths, filename=output_path, attributes=attrs)
    print(f"  ✅ Wrote to {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Transform pre-split SVG halves to create 'pizza slice removed' effect.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Remove a 60° slice, specifying center for each half
  python polar_squash.py radioactive_left.svg radioactive_right.svg --remove 60 \\
    --left-center 57.69 57.69 --right-center 0 57.69
  
  # Auto-detect centers (works if both halves share the same viewBox)
  python polar_squash.py design_left.svg design_right.svg --remove 90
  
  # Remove a 30° slice (subtle compression)
  python polar_squash.py logo_left.svg logo_right.svg --remove 30 \\
    --left-center 100 100 --right-center 0 100

Output:
  Creates {left}_compressed.svg and {right}_compressed.svg
  Import both into Illustrator and align at center to see the final result.
  
Tip: For split halves with different viewBoxes:
  - Left half: center is usually at (width, height/2)
  - Right half: center is usually at (0, height/2)
        """
    )
    parser.add_argument("left_input", help="Left half SVG filename")
    parser.add_argument("right_input", help="Right half SVG filename")
    parser.add_argument("--remove", dest="remove_angle", type=float, default=60.0,
                        help="How many degrees to remove from the circle (default = 60)")
    parser.add_argument("--left-center", nargs=2, type=float, metavar=("X", "Y"),
                        help="Center point for LEFT half in its coordinate system")
    parser.add_argument("--right-center", nargs=2, type=float, metavar=("X", "Y"),
                        help="Center point for RIGHT half in its coordinate system")
    args = parser.parse_args()
    
    if args.remove_angle <= 0 or args.remove_angle >= 360:
        print("❌ Error: --remove angle must be between 0 and 360 degrees")
        return
    
    # Calculate the target angle
    from_angle = 360.0
    to_angle = from_angle - args.remove_angle
    
    # Calculate per-hemisphere compression
    hemisphere_from = 180.0
    hemisphere_to = 180.0 * (to_angle / from_angle)
    
    print(f"🍕 Removing {args.remove_angle}° slice from 360° circle (result: {to_angle}°)")
    print(f"   Each hemisphere: {hemisphere_from}° → {hemisphere_to:.1f}°")
    
    # Get center coordinates for each half
    left_center_x = args.left_center[0] if args.left_center else None
    left_center_y = args.left_center[1] if args.left_center else None
    right_center_x = args.right_center[0] if args.right_center else None
    right_center_y = args.right_center[1] if args.right_center else None
    
    if left_center_x is not None or right_center_x is not None:
        print(f"   Using specified centers:")
        if left_center_x is not None:
            print(f"     Left: ({left_center_x}, {left_center_y})")
        if right_center_x is not None:
            print(f"     Right: ({right_center_x}, {right_center_y})")
    else:
        print(f"   Auto-detecting center from each file's viewBox")
    
    # Generate output filenames
    left_input_path = Path(args.left_input)
    right_input_path = Path(args.right_input)
    left_output = left_input_path.stem + "_compressed.svg"
    right_output = right_input_path.stem + "_compressed.svg"
    
    # Transform left half (offset by 180° - left side centered at 180°)
    transform_svg_half(args.left_input, left_output, hemisphere_from, hemisphere_to, 180, "left", left_center_x, left_center_y)
    
    # Transform right half (offset by 0° - right side centered at 0°)
    transform_svg_half(args.right_input, right_output, hemisphere_from, hemisphere_to, 0, "right", right_center_x, right_center_y)
    
    print(f"\n💡 Import both compressed files into Illustrator and align them to see the final design!")


if __name__ == "__main__":
    main()