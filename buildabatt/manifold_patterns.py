import math
from typing import Tuple, List, Dict, Any
from build123d import *
from buildabatt.geometry_exceptions import geometry_step
from buildabatt.diagnostics import emit_warning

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


# =============================================================================
# TRUNK GEOMETRY CLASSES
# =============================================================================

class TrunkGeometry:
    """Base class for manifold trunk geometries."""

    @classmethod
    def get_name(cls) -> str:
        raise NotImplementedError

    def validate(self, **kwargs):
        """Validate trunk parameters. Raise ValueError on bad config."""
        pass

    def get_layout(self, aa_x_min: float, aa_x_max: float,
                   dist_inlet_y: float, dist_outlet_y: float,
                   manifold_min_width: float, manifold_max_width: float,
                   inlet_coords: Tuple[float, float], outlet_coords: Tuple[float, float],
                   port_radius: float, **kwargs) -> List[dict]:
        raise NotImplementedError


class TrapezoidalTrunk(TrunkGeometry):
    """The original trapezoidal/rectangular manifold trunk."""

    @classmethod
    def get_name(cls) -> str:
        return "trapezoidal"

    @geometry_step("Generate Trapezoidal Trunk Layout", variables=["manifold_min_width", "manifold_max_width", "port_radius"])
    def get_layout(self, aa_x_min, aa_x_max, dist_inlet_y, dist_outlet_y,
                   manifold_min_width, manifold_max_width,
                   inlet_coords, outlet_coords, port_radius, **kwargs):
        layout = []
        # INLET TRUNK
        in_tl = (aa_x_min, dist_inlet_y)
        in_tr = (aa_x_max, dist_inlet_y)
        in_br = (aa_x_max, dist_inlet_y - manifold_min_width)
        in_bl = (aa_x_min, dist_inlet_y - manifold_max_width)
        layout.append({'type': 'polygon', 'points': [in_tl, in_tr, in_br, in_bl]})

        t_upper, _ = _get_tangent_points(inlet_coords, port_radius, in_tl)
        _, t_lower = _get_tangent_points(inlet_coords, port_radius, in_bl)
        layout.append({'type': 'polygon', 'points': [t_upper, in_tl, in_bl, t_lower, inlet_coords]})

        # OUTLET TRUNK
        out_bl = (aa_x_min, dist_outlet_y)
        out_br = (aa_x_max, dist_outlet_y)
        out_tr = (aa_x_max, dist_outlet_y + manifold_max_width)
        out_tl = (aa_x_min, dist_outlet_y + manifold_min_width)
        layout.append({'type': 'polygon', 'points': [out_bl, out_br, out_tr, out_tl]})

        t_lower, _ = _get_tangent_points(outlet_coords, port_radius, out_br)
        _, t_upper = _get_tangent_points(outlet_coords, port_radius, out_tr)
        layout.append({'type': 'polygon', 'points': [t_lower, out_br, out_tr, t_upper, outlet_coords]})

        return layout


class SerpentineTrunk(TrunkGeometry):
    """A serpentine channel trunk that snakes within the manifold rectangle.

    The user specifies:
      - serpentine_trunk_channel_width : width of the serpentine channel
      - serpentine_trunk_total_length  : desired total series path length

    The rectangular trunk area is defined by:
      - width  = aa_x_max - aa_x_min   (electrode_x)
      - height = manifold_max_width

    The turn radius is auto-calculated so the serpentine fits inside.
    """

    ARC_SEGMENTS = 16  # polygon approximation for semicircular turns

    @classmethod
    def get_name(cls) -> str:
        return "serpentine"

    def validate(self, **kwargs):
        cw = kwargs.get('serpentine_trunk_channel_width', 3.0)
        total_len = kwargs.get('serpentine_trunk_total_length', 300.0)
        manifold_max_width = kwargs.get('manifold_max_width', 15.0)
        electrode_x = kwargs.get('electrode_x', 130.0)

        if cw <= 0:
            raise ValueError("Serpentine trunk channel width must be > 0.")
        if total_len <= 0:
            raise ValueError("Serpentine trunk total length must be > 0.")
        if cw > manifold_max_width:
            raise ValueError(
                f"Serpentine trunk channel width ({cw}) exceeds manifold height ({manifold_max_width}).")

    @staticmethod
    def compute_geometry(electrode_x, manifold_max_width, channel_width, total_length):
        """Compute the number of passes and turn radius.

        Returns (n_passes, turn_radius, actual_total_length).
        Raises ValueError when the path cannot fit.
        """
        if electrode_x <= 0 or manifold_max_width <= 0:
            raise ValueError("Electrode width and manifold height must be > 0.")

        # Minimum passes needed to achieve the total length
        n_passes = max(1, math.ceil(total_length / electrode_x))

        # Iteratively find n_passes that fits in the available height
        while True:
            if n_passes == 1:
                # Single pass — just a straight channel, no turns needed
                turn_radius = 0.0
                break

            n_turns = n_passes - 1
            # Available height for channels + turns
            # n_passes channels of channel_width stacked, plus n_turns gaps
            # Each gap contains a semicircular turn whose outer diameter = 2*(turn_radius + channel_width)
            # The channel centers are spaced by (channel_width + 2*turn_radius)
            # Total height = n_passes * channel_width + n_turns * 2 * turn_radius
            # Solve: manifold_max_width = n_passes * channel_width + n_turns * 2 * turn_radius
            remaining = manifold_max_width - n_passes * channel_width
            if remaining < 0:
                raise ValueError(
                    f"Cannot fit {n_passes} passes of {channel_width}mm channel in "
                    f"{manifold_max_width}mm manifold height. "
                    f"Reduce total path length or channel width, or increase manifold max width.")

            turn_radius = remaining / (2.0 * n_turns)

            if turn_radius < 0:
                raise ValueError(
                    "Computed turn radius is negative. Reduce total path length or channel width.")

            break

        # Compute actual total path length (centerline)
        straight_length = n_passes * electrode_x
        turn_length = (n_passes - 1) * math.pi * (turn_radius + channel_width / 2.0) if n_passes > 1 else 0
        actual_total_length = straight_length + turn_length

        return n_passes, turn_radius, actual_total_length

    def _build_serpentine_polygon(self, x_start, x_end, y_start, channel_width,
                                  n_passes, turn_radius, direction_y):
        """Build a closed polygon for the serpentine channel.

        direction_y: -1 for inlet trunk (serpentine goes downward from dist_inlet_y),
                     +1 for outlet trunk (serpentine goes upward from dist_outlet_y).
        """
        cw = channel_width
        spacing = cw + 2 * turn_radius
        r_outer = turn_radius + cw
        r_inner = turn_radius
        
        bound_A = []
        bound_B = []

        for p in range(n_passes):
            # The last pass always goes left (starts right, ends left).
            # This ensures the open end of the last pass (which has no turn) is on the left side,
            # correctly aligning with the inlet port.
            going_right = ((n_passes - 1 - p) % 2 != 0)

            y_channel_top = y_start + direction_y * p * spacing
            y_center = y_channel_top + direction_y * cw / 2.0
            y_inner = y_center - direction_y * cw / 2.0
            y_outer = y_center + direction_y * cw / 2.0

            if going_right:
                straight_x1 = x_start + (r_outer if p > 0 else 0)
                straight_x2 = x_end - (r_outer if p < n_passes - 1 else 0)
                
                bound_A.append((straight_x1, y_inner))
                bound_A.append((straight_x2, y_inner))
                
                bound_B.append((straight_x1, y_outer))
                bound_B.append((straight_x2, y_outer))
                
                if p < n_passes - 1:
                    turn_cx = x_end - r_outer
                    turn_cy = y_center + direction_y * (cw / 2.0 + turn_radius)
                    
                    if direction_y < 0:
                        start_angle, end_angle = math.pi / 2, -math.pi / 2
                    else:
                        start_angle, end_angle = -math.pi / 2, math.pi / 2
                        
                    arc_A, arc_B = [], []
                    for i in range(self.ARC_SEGMENTS + 1):
                        t = i / self.ARC_SEGMENTS
                        angle = start_angle + t * (end_angle - start_angle)
                        arc_A.append((
                            turn_cx + r_outer * math.cos(angle),
                            turn_cy + r_outer * math.sin(angle)
                        ))
                        arc_B.append((
                            turn_cx + r_inner * math.cos(angle),
                            turn_cy + r_inner * math.sin(angle)
                        ))
                    
                    bound_A.extend(arc_A)
                    bound_B.extend(arc_B)
            else:
                # going left
                straight_x1 = x_end - (r_outer if p > 0 else 0)
                straight_x2 = x_start + (r_outer if p < n_passes - 1 else 0)
                
                bound_A.append((straight_x1, y_inner))
                bound_A.append((straight_x2, y_inner))
                
                bound_B.append((straight_x1, y_outer))
                bound_B.append((straight_x2, y_outer))
                
                if p < n_passes - 1:
                    turn_cx = x_start + r_outer
                    turn_cy = y_center + direction_y * (cw / 2.0 + turn_radius)
                    
                    if direction_y < 0:
                        start_angle, end_angle = math.pi / 2, 3 * math.pi / 2
                    else:
                        start_angle, end_angle = -math.pi / 2, -3 * math.pi / 2
                        
                    arc_A, arc_B = [], []
                    for i in range(self.ARC_SEGMENTS + 1):
                        t = i / self.ARC_SEGMENTS
                        angle = start_angle + t * (end_angle - start_angle)
                        arc_A.append((
                            turn_cx + r_outer * math.cos(angle),
                            turn_cy + r_outer * math.sin(angle)
                        ))
                        arc_B.append((
                            turn_cx + r_inner * math.cos(angle),
                            turn_cy + r_inner * math.sin(angle)
                        ))
                    
                    bound_A.extend(arc_A)
                    bound_B.extend(arc_B)
            
            if p < n_passes - 1:
                bound_A, bound_B = bound_B, bound_A

        bound_B.reverse()
        polygon_pts = bound_A + bound_B
        polygon_pts.append(polygon_pts[0])

        return {'type': 'polygon', 'points': polygon_pts}

    @geometry_step("Generate Serpentine Trunk Layout", variables=["manifold_min_width", "manifold_max_width", "serpentine_trunk_channel_width", "serpentine_trunk_total_length", "port_radius"])
    def get_layout(self, aa_x_min, aa_x_max, dist_inlet_y, dist_outlet_y,
                   manifold_min_width, manifold_max_width,
                   inlet_coords, outlet_coords, port_radius, **kwargs):
        cw = kwargs.get('serpentine_trunk_channel_width', 3.0)
        total_len = kwargs.get('serpentine_trunk_total_length', 300.0)

        electrode_x = aa_x_max - aa_x_min

        n_passes, turn_radius, actual_len = self.compute_geometry(
            electrode_x, manifold_max_width, cw, total_len
        )

        spacing = cw + 2 * turn_radius

        layout = []

        # --- INLET TRUNK ---
        # Serpentine goes downward from dist_inlet_y.
        # Pass 0 is at dist_inlet_y (connects to distribution channels).
        # Pass n-1 is the furthest down (connects to port via funnel).
        inlet_serp = self._build_serpentine_polygon(
            x_start=aa_x_min, x_end=aa_x_max,
            y_start=dist_inlet_y,
            channel_width=cw, n_passes=n_passes,
            turn_radius=turn_radius, direction_y=-1
        )
        layout.append(inlet_serp)

        # Funnel: connect port to the LAST pass (far from electrode)
        last_pass_idx = n_passes - 1
        last_pass_y_inner = dist_inlet_y - last_pass_idx * spacing  # near-electrode edge of last pass
        last_pass_y_outer = last_pass_y_inner - cw                  # far-from-electrode edge

        # The last pass always goes left, meaning its open end is on the left (aa_x_min).
        # We connect the port funnel to the left side where the flow enters.
        inlet_funnel_x = aa_x_min

        serp_entry_top = (inlet_funnel_x, last_pass_y_inner)
        serp_entry_bot = (inlet_funnel_x, last_pass_y_outer)
        try:
            t_upper, _ = _get_tangent_points(inlet_coords, port_radius, serp_entry_top)
            _, t_lower = _get_tangent_points(inlet_coords, port_radius, serp_entry_bot)
            layout.append({'type': 'polygon', 'points': [
                t_upper, serp_entry_top, serp_entry_bot, t_lower, inlet_coords
            ]})
        except ValueError:
            pass  # Port overlaps entry — skip funnel

        # --- OUTLET TRUNK ---
        # Serpentine goes upward from dist_outlet_y.
        # Pass 0 is at dist_outlet_y (connects to distribution channels).
        # Pass n-1 is the furthest up (connects to port via funnel).
        outlet_serp = self._build_serpentine_polygon(
            x_start=aa_x_min, x_end=aa_x_max,
            y_start=dist_outlet_y,
            channel_width=cw, n_passes=n_passes,
            turn_radius=turn_radius, direction_y=1
        )
        
        # Mirror all X coordinates about the electrode center to make the 
        # outlet path a horizontal reflection of the inlet path.
        x_center = (aa_x_min + aa_x_max) / 2.0
        mirrored_pts = [(2 * x_center - x, y) for (x, y) in outlet_serp['points']]
        # Reversing the list is CRITICAL to restore the polygon winding order 
        # (clockwise vs counter-clockwise) which mirroring reversed.
        outlet_serp['points'] = mirrored_pts[::-1]
        layout.append(outlet_serp)

        # Funnel: connect port to the LAST pass (far from electrode).
        last_pass_y_inner_out = dist_outlet_y + last_pass_idx * spacing  # near-electrode edge
        last_pass_y_outer_out = last_pass_y_inner_out + cw               # far-from-electrode edge

        # The last pass went left (started aa_x_max, ended aa_x_min).
        # After mirroring horizontally, it goes right (starts aa_x_min, ends aa_x_max).
        # We connect the port funnel to the open end of this pass (aa_x_max).
        outlet_funnel_x = aa_x_max

        # Connect port to the entry edge of the last pass
        serp_exit_bot = (outlet_funnel_x, last_pass_y_inner_out)
        serp_exit_top = (outlet_funnel_x, last_pass_y_outer_out)
        try:
            t_lower, _ = _get_tangent_points(outlet_coords, port_radius, serp_exit_bot)
            _, t_upper = _get_tangent_points(outlet_coords, port_radius, serp_exit_top)
            layout.append({'type': 'polygon', 'points': [
                t_lower, serp_exit_bot, serp_exit_top, t_upper, outlet_coords
            ]})
        except ValueError:
            pass  # Port overlaps exit — skip funnel

        return layout


TRUNK_GEOMETRIES = {
    "trapezoidal": TrapezoidalTrunk,
    "serpentine": SerpentineTrunk,
}

class ManifoldPattern:
    """Base class for all manifold distribution patterns."""
    
    @classmethod
    def get_name(cls) -> str:
        raise NotImplementedError
        
    def validate(self, **kwargs):
        """Validate if the pattern can be drawn with given parameters."""
        pass
        
    @geometry_step("Generate Straight Manifold Fingers", variables=["rib_thickness"])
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
        """Return coordinate layout for the manifold trunks.
        
        Delegates to the selected TrunkGeometry implementation.
        """
        trunk_type = kwargs.get('trunk_geometry', 'trapezoidal')
        trunk_cls = TRUNK_GEOMETRIES.get(trunk_type)
        if trunk_cls is None:
            emit_warning(
                "unknown_trunk_geometry",
                f"Unknown trunk_geometry '{trunk_type}'; fell back to 'trapezoidal'. "
                f"Valid options: {sorted(TRUNK_GEOMETRIES)}.",
                trunk_geometry=trunk_type,
            )
            trunk_cls = TrapezoidalTrunk
        trunk = trunk_cls()
        trunk.validate(**kwargs, manifold_max_width=manifold_max_width,
                       electrode_x=aa_x_max - aa_x_min)
        return trunk.get_layout(
            aa_x_min=aa_x_min, aa_x_max=aa_x_max,
            dist_inlet_y=dist_inlet_y, dist_outlet_y=dist_outlet_y,
            manifold_min_width=manifold_min_width, manifold_max_width=manifold_max_width,
            inlet_coords=inlet_coords, outlet_coords=outlet_coords,
            port_radius=port_radius, **kwargs
        )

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
        
    @geometry_step("Generate Straight Manifold Fingers", variables=["rib_thickness"])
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

    # Trunk layout now handled by ManifoldPattern base class via TrunkGeometry delegation


class SerpentineFingerPattern(StraightFingerPattern):
    """[DEPRECATED] Serpentine flow distribution finger pattern.

    DEPRECATION NOTICE:
    This manifold pattern has been deprecated and is NOT in use in the current version
    of the web application (removed from the frontend options). The code and logic
    are retained here strictly for backward compatibility with legacy build configurations.

    NOTE: Do NOT confuse this with `SerpentineTrunk` (the trunk geometry under
    Trunk Type), which remains active, fully supported, and unchanged.
    """

    @classmethod
    def get_name(cls) -> str:
        return "serpentine"
        
    def validate(self, **kwargs):
        """Validate serpentine fingers configuration (deprecated)."""
        emit_warning(
            "deprecated_manifold_pattern",
            "manifold_type 'serpentine' is deprecated and no longer offered in the webapp; "
            "it is kept only so legacy build files still generate.",
            severity="warning",
            manifold_type="serpentine",
        )
        amp = kwargs.get('serpentine_amplitude', 2.0)
        rib = kwargs.get('rib_thickness', 1.0)
        if amp > rib * 1.5:
            raise ValueError("Serpentine amplitude too large compared to rib thickness (may intersect).")
            
    @geometry_step("Generate Serpentine Manifold Fingers", variables=["rib_thickness", "serpentine_amplitude", "serpentine_bends"])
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
            
    @geometry_step("Generate Tiled Manifold Fingers", variables=["rib_thickness", "tiled_shape", "tiled_width", "tiled_height", "tiled_overlap"])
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
    """[DEPRECATED] Hierarchical branching flow distribution pattern.

    DEPRECATION NOTICE:
    This manifold pattern has been deprecated and is NOT in use in the current version
    of the web application (removed from the frontend options). The code and logic
    are retained here strictly for backward compatibility with legacy build configurations.
    """

    @classmethod
    def get_name(cls) -> str:
        return "hierarchical_branching"
        
    def validate(self, **kwargs):
        """Validate branching configuration (deprecated)."""
        emit_warning(
            "deprecated_manifold_pattern",
            "manifold_type 'hierarchical_branching' is deprecated and no longer offered in the webapp; "
            "it is kept only so legacy build files still generate.",
            severity="warning",
            manifold_type="hierarchical_branching",
        )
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

    @geometry_step("Generate Branching Manifold Fingers", variables=["rib_thickness", "root_mode", "manifold_max_width", "max_depth", "branching_factor", "branch_angle", "min_final_gap", "width_rule"])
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
        # Delegate to base class which uses TrunkGeometry system
        return super().get_trunk_layout(aa_x_min, aa_x_max, dist_inlet_y, dist_outlet_y, manifold_min_width, manifold_max_width, inlet_coords, outlet_coords, port_radius, **kwargs)



PATTERNS = {
    "straight": StraightFingerPattern,
    "tiled": TiledUnitCellPattern,
    # =========================================================================
    # DEPRECATED MANIFOLD PATTERNS
    # The following patterns are deprecated and not in use in the current version.
    # Retained for backward compatibility with legacy build configurations.
    # Note: Trunk geometry serpentine ('SerpentineTrunk') is separate and remains active.
    # =========================================================================
    "serpentine": SerpentineFingerPattern,
    "hierarchical_branching": HierarchicalBranchingPattern,
}

