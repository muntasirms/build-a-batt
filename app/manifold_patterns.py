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
        
    def get_fingers_layout(self, gaps_ascending: List[float], gaps_descending: List[float], 
                           aa_x_min: float, aa_x_max: float, 
                           aa_y_min: float, aa_y_max: float,
                           dist_inlet_y: float, dist_outlet_y: float,
                           rib_thickness: float, **kwargs) -> List[dict]:
        """Return coordinate layout for the flow channels."""
        raise NotImplementedError
        
    def get_trunk_layout(self, aa_x_min: float, aa_x_max: float, 
                         dist_inlet_y: float, dist_outlet_y: float,
                         manifold_min_width: float, manifold_max_width: float,
                         inlet_coords: Tuple[float, float], outlet_coords: Tuple[float, float],
                         port_radius: float, **kwargs) -> List[dict]:
        """Return coordinate layout for the manifold trunks."""
        raise NotImplementedError

    def build_fingers(self, **kwargs) -> Sketch:
        """Build the flow channels sketch from the layout."""
        layout = self.get_fingers_layout(**kwargs)
        with BuildSketch() as sketch:
            self._render_layout(layout)
        return sketch.sketch
        
    def build_trunk(self, **kwargs) -> Sketch:
        """Build the manifold trunks sketch from the layout."""
        layout = self.get_trunk_layout(**kwargs)
        with BuildSketch() as sketch:
            self._render_layout(layout)
        return sketch.sketch

    def _render_layout(self, layout: List[dict]):
        for item in layout:
            shape_type = item['type']
            if shape_type == 'rectangle':
                with Locations((item['cx'], item['cy'])):
                    Rectangle(item['w'], item['h'])
            elif shape_type == 'polygon':
                Polygon(item['points'])
            elif shape_type == 'circle':
                with Locations((item['cx'], item['cy'])):
                    Circle(item['r'])
            elif shape_type == 'polyline':
                # Deprecated, convert to polygon
                Polygon(item['points'])
            elif shape_type == 'clip_rect':
                with BuildSketch() as child_s:
                    self._render_layout(item['shapes'])
                    with Locations((item['cx'], item['cy'])):
                        Rectangle(item['w'], item['h'], mode=Mode.INTERSECT)
                add(child_s.sketch)


class StraightFingerPattern(ManifoldPattern):
    @classmethod
    def get_name(cls) -> str:
        return "straight"
        
    def get_fingers_layout(self, gaps_ascending, gaps_descending, aa_x_min, aa_x_max, aa_y_min, aa_y_max, dist_inlet_y, dist_outlet_y, rib_thickness, **kwargs) -> List[dict]:
        layout = []
        # INLET FINGERS
        current_x = aa_x_min
        finger_h = (aa_y_min + 1.0) - dist_inlet_y
        finger_cy = dist_inlet_y + finger_h/2
        for width in gaps_ascending:
            current_x += rib_thickness
            cx = current_x + width/2
            layout.append({'type': 'rectangle', 'cx': cx, 'cy': finger_cy, 'w': width, 'h': finger_h})
            current_x += width

        # OUTLET FINGERS
        current_x = aa_x_min
        finger_h = dist_outlet_y - (aa_y_max - 1.0)
        finger_cy = dist_outlet_y - finger_h/2
        for width in gaps_descending:
            current_x += rib_thickness
            cx = current_x + width/2
            layout.append({'type': 'rectangle', 'cx': cx, 'cy': finger_cy, 'w': width, 'h': finger_h})
            current_x += width
        return layout

    def get_trunk_layout(self, aa_x_min, aa_x_max, dist_inlet_y, dist_outlet_y, manifold_min_width, manifold_max_width, inlet_coords, outlet_coords, port_radius, **kwargs) -> List[dict]:
        layout = []
        # INLET TRUNK
        in_tl, in_tr = (aa_x_min, dist_inlet_y), (aa_x_max, dist_inlet_y)
        in_br, in_bl = (aa_x_max, dist_inlet_y - manifold_min_width), (aa_x_min, dist_inlet_y - manifold_max_width)
        layout.append({'type': 'polygon', 'points': [in_tl, in_tr, in_br, in_bl]})
        
        t_upper, _ = _get_tangent_points(inlet_coords, port_radius, in_tl)
        _, t_lower = _get_tangent_points(inlet_coords, port_radius, in_bl)
        layout.append({'type': 'polygon', 'points': [t_upper, in_tl, in_bl, t_lower, inlet_coords]})

        # OUTLET TRUNK
        out_bl, out_br = (aa_x_min, dist_outlet_y), (aa_x_max, dist_outlet_y)
        out_tr, out_tl = (aa_x_max, dist_outlet_y + manifold_max_width), (aa_x_min, dist_outlet_y + manifold_min_width)
        layout.append({'type': 'polygon', 'points': [out_bl, out_br, out_tr, out_tl]})

        t_lower, _ = _get_tangent_points(outlet_coords, port_radius, out_br)
        _, t_upper = _get_tangent_points(outlet_coords, port_radius, out_tr)
        layout.append({'type': 'polygon', 'points': [t_lower, out_br, out_tr, t_upper, outlet_coords]})
        
        return layout


class SerpentineFingerPattern(StraightFingerPattern):
    @classmethod
    def get_name(cls) -> str:
        return "serpentine"
        
    def validate(self, **kwargs):
        amp = kwargs.get('serpentine_amplitude', 2.0)
        rib = kwargs.get('rib_thickness', 1.0)
        if amp > rib * 1.5:
            raise ValueError("Serpentine amplitude too large compared to rib thickness (may intersect).")
            
    def get_fingers_layout(self, gaps_ascending, gaps_descending, aa_x_min, aa_x_max, aa_y_min, aa_y_max, dist_inlet_y, dist_outlet_y, rib_thickness, **kwargs) -> List[dict]:
        amp = kwargs.get('serpentine_amplitude', 2.0)
        bends = kwargs.get('serpentine_bends', 4)
        
        layout = []
        # INLET FINGERS
        current_x = aa_x_min
        finger_h = (aa_y_min + 1.0) - dist_inlet_y
        for width in gaps_ascending:
            current_x += rib_thickness
            cx = current_x + width/2
            layout.append(self._draw_serpentine(cx, dist_inlet_y, finger_h, width, amp, bends))
            current_x += width

        # OUTLET FINGERS
        current_x = aa_x_min
        finger_h = dist_outlet_y - (aa_y_max - 1.0)
        start_y = aa_y_max - 1.0
        for width in gaps_descending:
            current_x += rib_thickness
            cx = current_x + width/2
            layout.append(self._draw_serpentine(cx, start_y, finger_h, width, amp, bends))
            current_x += width
            
        return layout

    def _draw_serpentine(self, cx, start_y, h, width, amp, bends) -> dict:
        if bends == 0 or amp == 0:
            return {'type': 'rectangle', 'cx': cx, 'cy': start_y + h/2, 'w': width, 'h': h}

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
        return {'type': 'polygon', 'points': poly_pts}


class TiledUnitCellPattern(StraightFingerPattern):
    @classmethod
    def get_name(cls) -> str:
        return "tiled"
        
    def validate(self, **kwargs):
        unit_h = kwargs.get('tiled_height', 3.0)
        overlap = kwargs.get('tiled_overlap', 0.5)
        if overlap >= unit_h:
            raise ValueError("Tiled overlap cannot be greater than or equal to unit height.")
            
    def get_fingers_layout(self, gaps_ascending, gaps_descending, aa_x_min, aa_x_max, aa_y_min, aa_y_max, dist_inlet_y, dist_outlet_y, rib_thickness, **kwargs) -> List[dict]:
        shape = kwargs.get('tiled_shape', 'diamond')
        unit_w = kwargs.get('tiled_width', 3.0)
        unit_h = kwargs.get('tiled_height', 3.0)
        overlap = kwargs.get('tiled_overlap', 0.5)

        layout = []
        # INLET FINGERS
        current_x = aa_x_min
        finger_h = (aa_y_min + 1.0) - dist_inlet_y
        for width in gaps_ascending:
            current_x += rib_thickness
            cx = current_x + width/2
            layout.append(self._draw_tiles(cx, dist_inlet_y, finger_h, unit_w, unit_h, overlap, shape, direction=1))
            current_x += width

        # OUTLET FINGERS
        current_x = aa_x_min
        finger_h = dist_outlet_y - (aa_y_max - 1.0)
        start_y = aa_y_max - 1.0
        for width in gaps_descending:
            current_x += rib_thickness
            cx = current_x + width/2
            layout.append(self._draw_tiles(cx, start_y, finger_h, unit_w, unit_h, overlap, shape, direction=-1))
            current_x += width
            
        return layout

    def _draw_tiles(self, cx, start_y, h, unit_w, unit_h, overlap, shape, direction) -> dict:
        step = unit_h - overlap
        if step <= 0: step = unit_h * 0.5 
        num_tiles = max(1, int(h / step) + 2)
        
        shapes = []
        for i in range(-2, num_tiles + 2):
            cy = start_y + unit_h/2 + i * step
            
            # Skip if completely outside the bounding clip rectangle
            if cy + unit_h/2 < start_y or cy - unit_h/2 > start_y + h:
                continue
                
            if shape == 'circle':
                shapes.append({'type': 'circle', 'cx': cx, 'cy': cy, 'r': unit_w / 2})
            elif shape == 'diamond':
                shapes.append({'type': 'polygon', 'points': [
                    (cx, cy - unit_h/2),
                    (cx + unit_w/2, cy),
                    (cx, cy + unit_h/2),
                    (cx - unit_w/2, cy)
                ]})
            elif shape == 'droplet':
                r = unit_w/2
                if direction == 1:
                    pt_top = (cx, cy + unit_h/2)
                    p1 = (cx + r, cy - unit_h/2 + r)
                    p2 = (cx - r, cy - unit_h/2 + r)
                    # For wireframe approx, we can trace the droplet roughly as a polygon.
                    # A polygon approximation of the bottom arc + triangle:
                    arc_pts = []
                    for ang in range(0, 181, 30): # -180 to 0 in math logic is arc from right to left bottom
                        rad = math.radians(ang)
                        arc_pts.append((cx + r * math.cos(rad), (cy - unit_h/2 + r) - r * math.sin(rad)))
                    shapes.append({'type': 'polygon', 'points': [p2, pt_top, p1] + arc_pts})
                else:
                    pt_bot = (cx, cy - unit_h/2)
                    p1 = (cx + r, cy + unit_h/2 - r)
                    p2 = (cx - r, cy + unit_h/2 - r)
                    arc_pts = []
                    for ang in range(0, 181, 30): # top arc
                        rad = math.radians(ang)
                        arc_pts.append((cx + r * math.cos(rad), (cy + unit_h/2 - r) + r * math.sin(rad)))
                    shapes.append({'type': 'polygon', 'points': [p2, pt_bot, p1] + list(reversed(arc_pts))})
        
        return {
            'type': 'clip_rect',
            'cx': cx,
            'cy': start_y + h/2,
            'w': max(unit_w, 100) * 5,
            'h': h,
            'shapes': shapes
        }

import math

class HierarchicalBranchingPattern(ManifoldPattern):
    @classmethod
    def get_name(cls) -> str:
        return "hierarchical_branching"
        
    def validate(self, **kwargs):
        bf = kwargs.get('branching_factor', 2)
        md = kwargs.get('max_depth', 3)
        if bf < 2:
            raise ValueError("Branching factor must be >= 2")
        if md < 1:
            raise ValueError("Max depth must be >= 1")
            
    def _make_segment_polygon(self, ox, oy, dx, dy, length, width):
        px, py = -dy, dx
        p1 = (ox + px * width/2, oy + py * width/2)
        p2 = (ox - px * width/2, oy - py * width/2)
        end_x = ox + dx * length
        end_y = oy + dy * length
        p3 = (end_x - px * width/2, end_y - py * width/2)
        p4 = (end_x + px * width/2, end_y + py * width/2)
        return [p1, p2, p3, p4]

    def _rotate(self, dx, dy, angle_deg):
        angle_rad = math.radians(angle_deg)
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)
        return dx * cos_a - dy * sin_a, dx * sin_a + dy * cos_a

    def _symmetric_angles(self, n, total_angle):
        if n == 1:
            return [0.0]
        step = total_angle / (n - 1)
        start = -total_angle / 2
        return [start + i * step for i in range(n)]

    def _generate_branch(self, ox, oy, dx, dy, width, depth_rem, span, target_y, params):
        bf = params.get('branching_factor', 2)
        min_gap = params.get('min_final_gap', 2.0)
        
        is_leaf = False
        if depth_rem <= 1 or (span / bf) < min_gap:
            is_leaf = True
            
        if is_leaf:
            length = abs(target_y - oy) / abs(dy) if abs(dy) > 1e-6 else abs(target_y - oy)
            segment = {'type': 'polygon', 'points': self._make_segment_polygon(ox, oy, dx, dy, length, width)}
            return [segment]
            
        y_dist = abs(target_y - oy) / depth_rem
        length = y_dist / abs(dy) if abs(dy) > 1e-6 else y_dist
        
        segment = {'type': 'polygon', 'points': self._make_segment_polygon(ox, oy, dx, dy, length, width)}
        
        children = []
        child_span = span / bf
        w_rule = params.get('width_rule', 'area_preserving')
        if w_rule == 'area_preserving':
            child_width = width / math.sqrt(bf)
        elif w_rule == 'flow_preserving':
            child_width = width / bf
        else:
            child_width = width
            
        branch_ratio = params.get('branch_position_ratio', 0.8)
        bx = ox + dx * length * branch_ratio
        by = oy + dy * length * branch_ratio
        
        angles = self._symmetric_angles(bf, params.get('branch_angle', 30.0))
        for angle in angles:
            cx, cy = self._rotate(dx, dy, angle)
            children += self._generate_branch(bx, by, cx, cy, child_width, depth_rem - 1, child_span, target_y, params)
            
        return [segment] + children

    def get_fingers_layout(self, gaps_ascending, gaps_descending, aa_x_min, aa_x_max, aa_y_min, aa_y_max, dist_inlet_y, dist_outlet_y, rib_thickness, **kwargs) -> List[dict]:
        root_mode = kwargs.get('root_mode', 'segment')
        layout = []
        
        if root_mode == 'point':
            inlet_cx, inlet_cy = kwargs.get('inlet_coords', (0,0))
            span = aa_x_max - aa_x_min
            init_w = kwargs.get('manifold_max_width', 15.0)
            layout += self._generate_branch(inlet_cx, inlet_cy, 0.0, 1.0, init_w, kwargs.get('max_depth', 3), span, aa_y_min, kwargs)
            
            outlet_cx, outlet_cy = kwargs.get('outlet_coords', (0,0))
            layout += self._generate_branch(outlet_cx, outlet_cy, 0.0, -1.0, init_w, kwargs.get('max_depth', 3), span, aa_y_max, kwargs)
            
        else:
            current_x = aa_x_min
            for width in gaps_ascending:
                current_x += rib_thickness
                cx = current_x + width/2
                layout += self._generate_branch(cx, dist_inlet_y, 0.0, 1.0, width, kwargs.get('max_depth', 3), width, aa_y_min, kwargs)
                current_x += width
                
            current_x = aa_x_min
            for width in gaps_descending:
                current_x += rib_thickness
                cx = current_x + width/2
                layout += self._generate_branch(cx, dist_outlet_y, 0.0, -1.0, width, kwargs.get('max_depth', 3), width, aa_y_max, kwargs)
                current_x += width
                
        return layout

    def get_trunk_layout(self, aa_x_min, aa_x_max, dist_inlet_y, dist_outlet_y, manifold_min_width, manifold_max_width, inlet_coords, outlet_coords, port_radius, **kwargs) -> List[dict]:
        root_mode = kwargs.get('root_mode', 'segment')
        if root_mode == 'point':
            return []
            
        pattern = StraightFingerPattern()
        return pattern.get_trunk_layout(aa_x_min, aa_x_max, dist_inlet_y, dist_outlet_y, manifold_min_width, manifold_max_width, inlet_coords, outlet_coords, port_radius, **kwargs)



PATTERNS = {
    "straight": StraightFingerPattern,
    "serpentine": SerpentineFingerPattern,
    "tiled": TiledUnitCellPattern,
    "hierarchical_branching": HierarchicalBranchingPattern,
}

class HierarchicalBranchingPattern(ManifoldPattern):
    pass
