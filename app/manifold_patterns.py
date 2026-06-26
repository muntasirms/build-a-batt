import math
from typing import Tuple, List, Dict, Any
from build123d import *

def _get_tangent_points(circle_center, radius, target_point):
    cx, cy = circle_center
    px, py = target_point
    dx, dy = px - cx, py - cy
    dist = math.hypot(dx, dy)
    if dist < radius: raise ValueError("Target point is inside the circle")
    angle_to_p = math.atan2(dy, dx)
    offset_angle = math.acos(radius / dist)
    p1 = (cx + radius * math.cos(angle_to_p + offset_angle), cy + radius * math.sin(angle_to_p + offset_angle))
    p2 = (cx + radius * math.cos(angle_to_p - offset_angle), cy + radius * math.sin(angle_to_p - offset_angle))
    return p1, p2

class ManifoldPattern:
    """Base class for all manifold distribution patterns."""
    
    @classmethod
    def get_name(cls) -> str:
        raise NotImplementedError
        
    def validate(self, **kwargs):
        """Validate if the pattern can be drawn with given parameters."""
        pass
        
    def build_fingers(self, gaps_ascending: List[float], gaps_descending: List[float], 
                      aa_x_min: float, aa_x_max: float, 
                      aa_y_min: float, aa_y_max: float,
                      dist_inlet_y: float, dist_outlet_y: float,
                      rib_thickness: float, **kwargs) -> Sketch:
        """Build the flow channels between the manifold and the active area."""
        raise NotImplementedError
        
    def build_trunk(self, aa_x_min: float, aa_x_max: float, 
                    dist_inlet_y: float, dist_outlet_y: float,
                    manifold_min_width: float, manifold_max_width: float,
                    inlet_coords: Tuple[float, float], outlet_coords: Tuple[float, float],
                    port_radius: float, **kwargs) -> Sketch:
        """Build the manifold trunks connecting ports to fingers."""
        raise NotImplementedError


class StraightFingerPattern(ManifoldPattern):
    @classmethod
    def get_name(cls) -> str:
        return "straight"
        
    def build_fingers(self, gaps_ascending, gaps_descending, aa_x_min, aa_x_max, aa_y_min, aa_y_max, dist_inlet_y, dist_outlet_y, rib_thickness, **kwargs) -> Sketch:
        with BuildSketch() as sketch:
            # INLET FINGERS
            current_x = aa_x_min
            finger_h = (aa_y_min + 1.0) - dist_inlet_y
            finger_cy = dist_inlet_y + finger_h/2
            for width in gaps_ascending:
                current_x += rib_thickness
                cx = current_x + width/2
                with Locations((cx, finger_cy)): Rectangle(width, finger_h)
                current_x += width

            # OUTLET FINGERS
            current_x = aa_x_min
            finger_h = dist_outlet_y - (aa_y_max - 1.0)
            finger_cy = dist_outlet_y - finger_h/2
            for width in gaps_descending:
                current_x += rib_thickness
                cx = current_x + width/2
                with Locations((cx, finger_cy)): Rectangle(width, finger_h)
                current_x += width
        return sketch.sketch

    def build_trunk(self, aa_x_min, aa_x_max, dist_inlet_y, dist_outlet_y, manifold_min_width, manifold_max_width, inlet_coords, outlet_coords, port_radius, **kwargs) -> Sketch:
        with BuildSketch() as sketch:
            # INLET TRUNK
            in_tl, in_tr = (aa_x_min, dist_inlet_y), (aa_x_max, dist_inlet_y)
            in_br, in_bl = (aa_x_max, dist_inlet_y - manifold_min_width), (aa_x_min, dist_inlet_y - manifold_max_width)
            with BuildLine(): Polyline([in_tl, in_tr, in_br, in_bl, in_tl])
            make_face()
            
            t_upper, _ = _get_tangent_points(inlet_coords, port_radius, in_tl)
            _, t_lower = _get_tangent_points(inlet_coords, port_radius, in_bl)
            with BuildLine(): 
                Polyline([t_upper, in_tl, in_bl, t_lower])
                Polyline([t_lower, inlet_coords, t_upper])
            make_face()

            # OUTLET TRUNK
            out_bl, out_br = (aa_x_min, dist_outlet_y), (aa_x_max, dist_outlet_y)
            out_tr, out_tl = (aa_x_max, dist_outlet_y + manifold_max_width), (aa_x_min, dist_outlet_y + manifold_min_width)
            with BuildLine(): Polyline([out_bl, out_br, out_tr, out_tl, out_bl])
            make_face()

            t_lower, _ = _get_tangent_points(outlet_coords, port_radius, out_br)
            _, t_upper = _get_tangent_points(outlet_coords, port_radius, out_tr)
            with BuildLine():
                Polyline([t_lower, out_br, out_tr, t_upper])
                Polyline([t_upper, outlet_coords, t_lower])
            make_face()
        return sketch.sketch


class SerpentineFingerPattern(StraightFingerPattern):
    @classmethod
    def get_name(cls) -> str:
        return "serpentine"
        
    def validate(self, **kwargs):
        amp = kwargs.get('serpentine_amplitude', 2.0)
        rib = kwargs.get('rib_thickness', 1.0)
        if amp > rib * 1.5:
            raise ValueError("Serpentine amplitude too large compared to rib thickness (may intersect).")
            
    def build_fingers(self, gaps_ascending, gaps_descending, aa_x_min, aa_x_max, aa_y_min, aa_y_max, dist_inlet_y, dist_outlet_y, rib_thickness, **kwargs) -> Sketch:
        amp = kwargs.get('serpentine_amplitude', 2.0)
        bends = kwargs.get('serpentine_bends', 4)
        
        with BuildSketch() as sketch:
            # INLET FINGERS
            current_x = aa_x_min
            finger_h = (aa_y_min + 1.0) - dist_inlet_y
            for width in gaps_ascending:
                current_x += rib_thickness
                cx = current_x + width/2
                self._draw_serpentine(cx, dist_inlet_y, finger_h, width, amp, bends)
                current_x += width

            # OUTLET FINGERS
            current_x = aa_x_min
            finger_h = dist_outlet_y - (aa_y_max - 1.0)
            start_y = aa_y_max - 1.0
            for width in gaps_descending:
                current_x += rib_thickness
                cx = current_x + width/2
                self._draw_serpentine(cx, start_y, finger_h, width, amp, bends)
                current_x += width
        return sketch.sketch
        
    def _draw_serpentine(self, cx, start_y, h, width, amp, bends):
        if bends == 0 or amp == 0:
            with Locations((cx, start_y + h/2)): Rectangle(width, h)
            return

        pts_left = []
        pts_right = []
        seg_h = h / (bends + 1)
        
        pts_left.append((cx - width/2, start_y))
        pts_right.append((cx + width/2, start_y))
        
        for i in range(1, bends + 1):
            y = start_y + i * seg_h
            shift = amp if i % 2 == 1 else -amp
            pts_left.append((cx - width/2 + shift, y))
            pts_right.append((cx + width/2 + shift, y))
            
        pts_left.append((cx - width/2, start_y + h))
        pts_right.append((cx + width/2, start_y + h))
        
        pts_right.reverse()
        poly_pts = pts_left + pts_right + [pts_left[0]]
        
        with BuildLine():
            Polyline(poly_pts)
        make_face()


class TiledUnitCellPattern(StraightFingerPattern):
    @classmethod
    def get_name(cls) -> str:
        return "tiled"
        
    def validate(self, **kwargs):
        unit_h = kwargs.get('tiled_height', 3.0)
        overlap = kwargs.get('tiled_overlap', 0.5)
        if overlap >= unit_h:
            raise ValueError("Tiled overlap cannot be greater than or equal to unit height.")
            
    def build_fingers(self, gaps_ascending, gaps_descending, aa_x_min, aa_x_max, aa_y_min, aa_y_max, dist_inlet_y, dist_outlet_y, rib_thickness, **kwargs) -> Sketch:
        shape = kwargs.get('tiled_shape', 'diamond')
        unit_w = kwargs.get('tiled_width', 3.0)
        unit_h = kwargs.get('tiled_height', 3.0)
        overlap = kwargs.get('tiled_overlap', 0.5)

        with BuildSketch() as sketch:
            # INLET FINGERS
            current_x = aa_x_min
            finger_h = (aa_y_min + 1.0) - dist_inlet_y
            for width in gaps_ascending:
                current_x += rib_thickness
                cx = current_x + width/2
                self._draw_tiles(cx, dist_inlet_y, finger_h, unit_w, unit_h, overlap, shape, direction=1)
                current_x += width

            # OUTLET FINGERS
            current_x = aa_x_min
            finger_h = dist_outlet_y - (aa_y_max - 1.0)
            start_y = aa_y_max - 1.0
            for width in gaps_descending:
                current_x += rib_thickness
                cx = current_x + width/2
                self._draw_tiles(cx, start_y, finger_h, unit_w, unit_h, overlap, shape, direction=-1)
                current_x += width
                
        return sketch.sketch

    def _draw_tiles(self, cx, start_y, h, unit_w, unit_h, overlap, shape, direction):
        step = unit_h - overlap
        if step <= 0: step = unit_h * 0.5 
        num_tiles = max(1, int(h / step) + 2)
        
        with BuildSketch() as child_s:
            for i in range(-2, num_tiles + 2):
                cy = start_y + unit_h/2 + i * step
                if shape == 'circle':
                    with Locations((cx, cy)):
                        Circle(unit_w / 2)
                elif shape == 'diamond':
                    Polygon([
                        (cx, cy - unit_h/2),
                        (cx + unit_w/2, cy),
                        (cx, cy + unit_h/2),
                        (cx - unit_w/2, cy)
                    ])
                elif shape == 'droplet':
                    with BuildLine():
                        r = unit_w/2
                        if direction == 1:
                            pt_top = (cx, cy + unit_h/2)
                            p1 = (cx + r, cy - unit_h/2 + r)
                            p2 = (cx - r, cy - unit_h/2 + r)
                            CenterArc((cx, cy - unit_h/2 + r), r, 0, -180)
                            Polyline([p2, pt_top, p1])
                        else:
                            pt_bot = (cx, cy - unit_h/2)
                            p1 = (cx + r, cy + unit_h/2 - r)
                            p2 = (cx - r, cy + unit_h/2 - r)
                            CenterArc((cx, cy + unit_h/2 - r), r, 0, 180)
                            Polyline([p2, pt_bot, p1])
                    make_face()
            
            with Locations((cx, start_y + h/2)):
                Rectangle(max(unit_w, 100) * 5, h, mode=Mode.INTERSECT)
                
        add(child_s.sketch)

PATTERNS = {
    "straight": StraightFingerPattern,
    "serpentine": SerpentineFingerPattern,
    "tiled": TiledUnitCellPattern,
}
