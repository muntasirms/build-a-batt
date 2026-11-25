import math
from typing import Tuple, List, Union, Literal, Optional
from build123d import *
try:
    from ocp_vscode import *
except ImportError:
    pass
from buildabatt.manifold_patterns import PATTERNS, _get_tangent_points
from buildabatt.geometry_exceptions import geometry_step, GeometryStepError
from buildabatt.diagnostics import emit_warning

CELL_ARCHITECTURES = ("battery", "fcdi_3", "fcdi_4")

class FlowCellGenerator:
    """
    A parametric generator for flow battery cell components.
    """

    def __init__(
        self,
        plate_x: float = 200.0,
        plate_y: float = 200.0,
        electrode_gap: float = 1.0, 
        electrode_x: float = 130.0,
        electrode_y: float = 130.0,
        manifold_wall_thickness: float = 0.0,
        manifold_max_width: float = 15,
        manifold_min_width: float = 10.0,
        distribution_length: float = 0.0,
        distribution_growth_rate: float = 0.05,
        rib_thickness: float = 1.0,
        distribution_pattern: str = "exp",
        manifold_type: str = "straight",  # "straight" or "tiled". ("serpentine" & "hierarchical_branching" are DEPRECATED)
        # Deprecated serpentine finger parameters:
        serpentine_amplitude: float = 2.0,
        serpentine_bends: int = 4,
        # Tiled unit cell parameters:
        tiled_shape: str = "diamond",
        tiled_width: float = 3.0,
        tiled_height: float = 3.0,
        tiled_overlap: float = 0.5,
        # Deprecated hierarchical branching parameters:
        branching_factor: int = 2,
        max_depth: int = 3,
        min_final_gap: float = 2.0,
        width_rule: str = "area_preserving",
        branch_angle: float = 30.0,
        branch_position_ratio: float = 0.8,
        root_mode: str = "segment",
        trunk_geometry: str = "trapezoidal",
        serpentine_trunk_channel_width: float = 3.0,
        serpentine_trunk_total_length: float = 300.0,
        liquid_port_diameter: float = 10.0,
        port_inset_ratio: float = 0.125,
        grommet_outer_diameter: float = 18.0,
        grommet_fit_tolerance: float = 0.25,
        bolts_per_side: int = 3,
        bolt_diameter: float = 6.3,
        fillet_ratio: float = 0.04,
        endplate_x_offset: float = 20.0,
        endplate_y_offset: float = 20.0,
        gasket_x_offset: float = 0.0,
        gasket_y_offset: float = 0.0,
        current_collector_x_offset: float = 0.0,
        current_collector_y_offset: float = 0.0,
        current_collector_tab_length: float = 50.0,
        current_collector_tab_width: float = 30.0,
        current_collector_tab_hole_radius: float = 4.15,
        
        # FIX: Added endplate_z here so it can catch the parameter from FastAPI
        endplate_z: float = 12.0,
        
        use_hose_barbs: bool = False,
        barb_total_height: float = 20.0,
        barb_inner_radius: float = 3.0,
        barb_stem_radius: float = 4.5,
        barb_outer_radius: float = 6.0,
        barb_count: int = 3,
        barb_base_fillet: float = 3.0,
        num_cells: int = 1,
        cell_architecture: str = "battery",
        middle_gap: float = 1.0,
        middle_chamber_pairs: int = 1,

        # Middle (Stream 3 / Concentrate) Manifold Settings
        middle_manifold_max_width: Optional[float] = None,
        middle_manifold_min_width: Optional[float] = None,
        middle_distribution_length: Optional[float] = None,
        middle_distribution_growth_rate: Optional[float] = None,
        middle_rib_thickness: Optional[float] = None,
        middle_distribution_pattern: Optional[str] = None,
        middle_trunk_geometry: Optional[str] = None,

        # Diluate (Stream 4 / Diluent) Manifold Settings
        diluate_manifold_max_width: Optional[float] = None,
        diluate_manifold_min_width: Optional[float] = None,
        diluate_distribution_length: Optional[float] = None,
        diluate_distribution_growth_rate: Optional[float] = None,
        diluate_rib_thickness: Optional[float] = None,
        diluate_distribution_pattern: Optional[str] = None,
        diluate_trunk_geometry: Optional[str] = None,

        **kwargs
    ):
        # Former names (see buildabatt.parameters.RENAMED_KEYS), for direct API callers.
        if "plate_z_flow" in kwargs:
            electrode_gap = kwargs.pop("plate_z_flow")
        if "middle_frame_thickness" in kwargs:
            middle_gap = kwargs.pop("middle_frame_thickness")
        self.num_cells = num_cells
        if cell_architecture not in CELL_ARCHITECTURES:
            emit_warning(
                "unknown_cell_architecture",
                f"Unknown cell_architecture '{cell_architecture}'; generated as a 2-stream 'battery'. "
                f"Valid options: {list(CELL_ARCHITECTURES)}.",
                step="Parameter Validation",
                cell_architecture=cell_architecture,
            )
        self.cell_architecture = cell_architecture
        self.middle_gap = middle_gap
        self.middle_chamber_pairs = middle_chamber_pairs
        self.plate_x = plate_x
        self.plate_y = plate_y
        self.electrode_gap = electrode_gap
        self.electrode_x = electrode_x
        self.electrode_y = electrode_y
        self.manifold_wall_thickness = manifold_wall_thickness
        self.manifold_channel_depth = electrode_gap - (manifold_wall_thickness * 2)
        self.manifold_max_width = manifold_max_width
        self.manifold_min_width = manifold_min_width
        self.dist_len = distribution_length
        self.dist_rate = distribution_growth_rate
        self.rib_thickness = rib_thickness
        self.dist_pattern = distribution_pattern
        self.manifold_type = manifold_type
        self.serpentine_amplitude = serpentine_amplitude
        self.serpentine_bends = serpentine_bends
        self.tiled_shape = tiled_shape
        self.tiled_width = tiled_width
        self.tiled_height = tiled_height
        self.tiled_overlap = tiled_overlap
        self.branching_factor = branching_factor
        self.max_depth = max_depth
        self.min_final_gap = min_final_gap
        self.width_rule = width_rule
        self.branch_angle = branch_angle
        self.branch_position_ratio = branch_position_ratio
        self.root_mode = root_mode
        self.trunk_geometry = trunk_geometry
        self.serpentine_trunk_channel_width = serpentine_trunk_channel_width
        self.serpentine_trunk_total_length = serpentine_trunk_total_length

        # Middle (Stream 3 / Concentrate) settings (fall back to electrode settings if None)
        self.middle_manifold_max_width = middle_manifold_max_width if middle_manifold_max_width is not None else self.manifold_max_width
        self.middle_manifold_min_width = middle_manifold_min_width if middle_manifold_min_width is not None else self.manifold_min_width
        self.middle_dist_len = middle_distribution_length if middle_distribution_length is not None else self.dist_len
        self.middle_rib_thickness = middle_rib_thickness if middle_rib_thickness is not None else self.rib_thickness
        self.middle_dist_rate = middle_distribution_growth_rate if middle_distribution_growth_rate is not None else self.dist_rate
        self.middle_dist_pattern = middle_distribution_pattern if middle_distribution_pattern is not None else self.dist_pattern
        self.middle_trunk_geometry = middle_trunk_geometry if middle_trunk_geometry is not None else self.trunk_geometry

        # Diluate (Stream 4 / Diluent) settings (fall back to middle settings if None)
        self.diluate_manifold_max_width = diluate_manifold_max_width if diluate_manifold_max_width is not None else self.middle_manifold_max_width
        self.diluate_manifold_min_width = diluate_manifold_min_width if diluate_manifold_min_width is not None else self.middle_manifold_min_width
        self.diluate_dist_len = diluate_distribution_length if diluate_distribution_length is not None else self.middle_dist_len
        self.diluate_rib_thickness = diluate_rib_thickness if diluate_rib_thickness is not None else self.middle_rib_thickness
        self.diluate_dist_rate = diluate_distribution_growth_rate if diluate_distribution_growth_rate is not None else self.middle_dist_rate
        self.diluate_dist_pattern = diluate_distribution_pattern if diluate_distribution_pattern is not None else self.middle_dist_pattern
        self.diluate_trunk_geometry = diluate_trunk_geometry if diluate_trunk_geometry is not None else self.middle_trunk_geometry
        if self.cell_architecture in ("fcdi_3", "fcdi_4"):
            chambers = [("middle", middle_trunk_geometry, self.middle_trunk_geometry)]
            if self.cell_architecture == "fcdi_4":
                chambers.append(("diluate", diluate_trunk_geometry, self.diluate_trunk_geometry))
            for chamber, explicit, effective in chambers:
                if effective != "trapezoidal":
                    inherited = explicit is None
                    emit_warning(
                        "parameter_not_applied",
                        f"{chamber}_trunk_geometry resolved to '{effective}'"
                        + (" (inherited from the electrode-stream settings)" if inherited else "")
                        + f", but {chamber} chambers currently always use a tapered (trapezoidal) trunk.",
                        severity="info" if inherited else "warning",
                        step="Parameter Validation",
                        parameter=f"{chamber}_trunk_geometry",
                        value=effective,
                    )

        self.port_dia = liquid_port_diameter
        self.port_radius = liquid_port_diameter / 2
        self.port_inset = port_inset_ratio

        self.grommet_outer_diameter = grommet_outer_diameter
        self.grommet_fit_tolerance = grommet_fit_tolerance
        if self.grommet_outer_diameter <= self.port_dia:
            raise GeometryStepError(
                failed_step="Parameter Validation",
                method_name="__init__",
                step_parameters={
                    "liquid_port_diameter": self.port_dia,
                    "grommet_outer_diameter": self.grommet_outer_diameter
                },
                raw_exception=f"grommet_outer_diameter must be greater than liquid_port_diameter (got grommet_outer_diameter={self.grommet_outer_diameter}, liquid_port_diameter={self.port_dia})"
            )
        self.cc_port_bore_diameter = self.grommet_outer_diameter

        self.bolts_per_side = bolts_per_side
        self.bolt_dia = bolt_diameter
        self.fillet_ratio = fillet_ratio

        self.endplate_x_offset = endplate_x_offset
        self.endplate_y_offset = endplate_y_offset
        self.gasket_x_offset = gasket_x_offset
        self.gasket_y_offset = gasket_y_offset
        self.cc_x_offset = current_collector_x_offset
        self.cc_y_offset = current_collector_y_offset
        self.cc_tab_length = current_collector_tab_length
        self.cc_tab_width = current_collector_tab_width
        self.cc_tab_hole_radius = current_collector_tab_hole_radius

        self.endplate_z = endplate_z
        self.use_hose_barbs = use_hose_barbs
        self.barb_total_height = barb_total_height
        self.barb_inner_radius = barb_inner_radius
        self.barb_stem_radius = barb_stem_radius
        self.barb_outer_radius = barb_outer_radius
        self.barb_count = barb_count
        self.barb_base_fillet = barb_base_fillet

        self.inlet_coords = (plate_x * self.port_inset, plate_y * self.port_inset)
        self.outlet_coords = (plate_x * (1 - self.port_inset), plate_y * (1 - self.port_inset))
        self.dummy_coords = [
            (plate_x * self.port_inset, plate_y * (1 - self.port_inset)),
            (plate_x * (1 - self.port_inset), plate_y * self.port_inset)
        ]
        self.primary_port_coords = self.dummy_coords + [self.inlet_coords, self.outlet_coords]

        # Orthogonal ports for FCDI (1x port_inset in X, 2x port_inset in Y on left & right margins)
        self.orthogonal_inlet_coords = (plate_x * self.port_inset, plate_y * 2 * self.port_inset)
        self.orthogonal_outlet_coords = (plate_x * (1 - self.port_inset), plate_y * (1 - 2 * self.port_inset))
        self.orthogonal_dummy_coords = [
            (plate_x * self.port_inset, plate_y * (1 - 2 * self.port_inset)),
            (plate_x * (1 - self.port_inset), plate_y * 2 * self.port_inset)
        ]
        if self.cell_architecture in ("fcdi_3", "fcdi_4"):
            self.orthogonal_port_coords = [
                self.orthogonal_inlet_coords,
                self.orthogonal_dummy_coords[0],
                self.orthogonal_outlet_coords,
                self.orthogonal_dummy_coords[1]
            ]
            self.all_port_coords = self.primary_port_coords + self.orthogonal_port_coords
        else:
            self.orthogonal_port_coords = []
            self.all_port_coords = self.primary_port_coords

        # Validate bolt-to-port clearances
        bolt_locs = self._build_bolt_locations()
        min_clearance = (self.grommet_outer_diameter / 2) + (self.bolt_dia / 2) + 1.0
        for port in self.all_port_coords:
            for bolt in bolt_locs:
                dist = math.hypot(port[0] - bolt[0], port[1] - bolt[1])
                if dist < min_clearance:
                    raise GeometryStepError(
                        failed_step="Parameter Validation",
                        method_name="__init__",
                        step_parameters={
                            "port": port,
                            "bolt": bolt,
                            "distance": round(dist, 2),
                            "min_clearance": round(min_clearance, 2)
                        },
                        raw_exception=f"Port at {port} is too close to bolt at {bolt} (distance {dist:.1f}mm < required {min_clearance:.1f}mm). Adjust port_inset_ratio or bolts_per_side."
                    )


    # ==========================================================================
    # HELPER METHODS
    # ==========================================================================

    @staticmethod
    def _layout_rectangles(Ltotal, rect_width, growth="exp", rate=0.2, lead_margin=None, trail_margin=None, min_first_gap=2, max_gap=None):
        if lead_margin is None or trail_margin is None:
            lead_margin = rect_width * 2
            trail_margin = -rect_width * 3
        Luse = Ltotal - lead_margin - trail_margin
        if Luse <= 0 or rect_width <= 0: return [], 0, 0.0, []
        
        def f(i):
            if growth == "exp": return (1.0 + rate)**i
            elif growth == "arith": return 1.0 + rate * i
            elif growth == "power": return float(i+1)**rate
            else: raise ValueError

        def calculate_sum_weights(num_gaps):
            if num_gaps <= 0: return 0.0
            if growth == "exp":
                r = 1.0 + rate
                if abs(r - 1.0) < 1e-12: return float(num_gaps)
                return (1.0 - r**num_gaps) / (1.0 - r)
            elif growth == "arith":
                return (num_gaps / 2.0) * (2.0 + (num_gaps - 1) * rate)
            return sum(f(i) for i in range(num_gaps))

        N_theoretical_max = int(Luse // rect_width)
        bestN, best_s0 = 0, 0.0
        
        for N in range(N_theoretical_max, 1, -1):
            num_gaps = N - 1
            length_solids = N * rect_width
            length_fluid = Luse - length_solids
            if length_fluid <= 0: continue
            total_weight = calculate_sum_weights(num_gaps)
            if total_weight <= 0: continue
            s0 = length_fluid / total_weight
            s_last = s0 * f(num_gaps - 1)

            if min(s0, s_last) >= min_first_gap:
                if max_gap is not None and max(s0, s_last) > max_gap: continue 
                bestN, best_s0 = N, s0
                break

        if bestN == 0: return [], 0, 0.0, []

        gaps = [best_s0 * f(i) for i in range(bestN - 1)]
        positions = []
        x = lead_margin
        for j in range(bestN):
            positions.append(x)
            x += rect_width
            if j < bestN - 1: x += gaps[j]
        return positions, bestN, best_s0, gaps

    def _distribution_gaps(self, span, rib_thickness, pattern, rate, stream) -> List[float]:
        """Channel gaps across the electrode edge, warning if none fit."""
        _, _, _, gaps = self._layout_rectangles(span, rect_width=rib_thickness, growth=pattern, rate=rate)
        if not gaps:
            emit_warning(
                "no_distribution_channels",
                f"No {stream} distribution channels could be laid out across the {span:g} mm electrode edge "
                f"(rib thickness {rib_thickness:g} mm, '{pattern}' spacing, growth rate {rate:g}); "
                "electrolyte will only reach the electrode through the trunk. "
                "Reduce rib thickness or the growth rate.",
                stream=stream,
                electrode_span=span,
                rib_thickness=rib_thickness,
                distribution_pattern=pattern,
                distribution_growth_rate=rate,
            )
        return gaps

    def _get_pattern(self):
        pattern_cls = PATTERNS.get(self.manifold_type)
        if pattern_cls is None:
            emit_warning(
                "unknown_manifold_type",
                f"Unknown manifold_type '{self.manifold_type}'; fell back to 'straight'. "
                f"Valid options: {sorted(PATTERNS)}.",
                manifold_type=self.manifold_type,
            )
            pattern_cls = PATTERNS["straight"]
        return pattern_cls()

    def _build_bolt_locations(self) -> List[Tuple[float, float]]:
        boltX = [self.plate_x / (self.bolts_per_side + 1) * i for i in range(1, self.bolts_per_side + 1)]
        boltY = [self.plate_y / (self.bolts_per_side + 1) * i for i in range(1, self.bolts_per_side + 1)]
        return ([(x, 0) for x in boltX] + [(x, self.plate_y) for x in boltX] + 
                [(0, y) for y in boltY] + [(self.plate_x, y) for y in boltY])

    def _build_channels_sketch(self) -> Sketch:
        aa_x_min, aa_x_max = (self.plate_x - self.electrode_x) / 2, (self.plate_x + self.electrode_x) / 2
        aa_y_min, aa_y_max = (self.plate_y - self.electrode_y) / 2, (self.plate_y + self.electrode_y) / 2
        dist_inlet_y, dist_outlet_y = aa_y_min - self.dist_len, aa_y_max + self.dist_len

        gaps_ascending = self._distribution_gaps(
            self.electrode_x, self.rib_thickness, self.dist_pattern, self.dist_rate, stream="electrode"
        )
        gaps_descending = list(reversed(gaps_ascending))

        pattern = self._get_pattern()
        pattern.validate(
            rib_thickness=self.rib_thickness, 
            serpentine_amplitude=self.serpentine_amplitude,
            serpentine_bends=self.serpentine_bends,
            distribution_length=self.dist_len,
            tiled_shape=self.tiled_shape,
            tiled_width=self.tiled_width,
            tiled_height=self.tiled_height,
            tiled_overlap=self.tiled_overlap,
            branching_factor=self.branching_factor,
            max_depth=self.max_depth,
            min_final_gap=self.min_final_gap,
            width_rule=self.width_rule,
            branch_angle=self.branch_angle,
            branch_position_ratio=self.branch_position_ratio,
            root_mode=self.root_mode
        )

        with BuildSketch() as sketch:
            fingers = pattern.build_fingers(
                gaps_ascending=gaps_ascending, gaps_descending=gaps_descending,
                aa_x_min=aa_x_min, aa_x_max=aa_x_max,
                aa_y_min=aa_y_min, aa_y_max=aa_y_max,
                dist_inlet_y=dist_inlet_y, dist_outlet_y=dist_outlet_y,
                rib_thickness=self.rib_thickness,
                serpentine_amplitude=self.serpentine_amplitude,
                serpentine_bends=self.serpentine_bends,
                tiled_shape=self.tiled_shape,
                tiled_width=self.tiled_width,
                tiled_height=self.tiled_height,
                tiled_overlap=self.tiled_overlap
            )
            add(fingers)
            
            trunk = pattern.build_trunk(
                aa_x_min=aa_x_min, aa_x_max=aa_x_max,
                dist_inlet_y=dist_inlet_y, dist_outlet_y=dist_outlet_y,
                manifold_min_width=self.manifold_min_width, manifold_max_width=self.manifold_max_width,
                inlet_coords=self.inlet_coords, outlet_coords=self.outlet_coords,
                port_radius=self.port_radius,
                trunk_geometry=self.trunk_geometry,
                serpentine_trunk_channel_width=self.serpentine_trunk_channel_width,
                serpentine_trunk_total_length=self.serpentine_trunk_total_length
            )
            add(trunk)
            
        return sketch.sketch

    def get_middle_layout(self, chamber_type="middle") -> Tuple[List[dict], List[dict]]:
        """
        Returns (fingers_layout, trunks_layout) for horizontal cross-flow in middle chambers.
        Left trunk connects to nearest electrode corners: (dist_inlet_x, aa_y_min) and (dist_inlet_x, aa_y_max).
        Right trunk connects to nearest electrode corners: (dist_outlet_x, aa_y_min) and (dist_outlet_x, aa_y_max).
        """
        aa_x_min, aa_x_max = (self.plate_x - self.electrode_x) / 2, (self.plate_x + self.electrode_x) / 2
        aa_y_min, aa_y_max = (self.plate_y - self.electrode_y) / 2, (self.plate_y + self.electrode_y) / 2

        if chamber_type == "diluate":
            inlet_port = self.orthogonal_dummy_coords[0]   # Top-left (P6)
            outlet_port = self.orthogonal_dummy_coords[1]  # Bottom-right (P8)
            inlet_taper_top = True
            outlet_taper_top = False
            manifold_max_w = self.diluate_manifold_max_width
            manifold_min_w = self.diluate_manifold_min_width
            dist_l = self.diluate_dist_len
            rib_t = self.diluate_rib_thickness
            dist_p = self.diluate_dist_pattern
            dist_r = self.diluate_dist_rate
        else:
            inlet_port = self.orthogonal_inlet_coords      # Bottom-left (P5)
            outlet_port = self.orthogonal_outlet_coords    # Top-right (P7)
            inlet_taper_top = False
            outlet_taper_top = True
            manifold_max_w = self.middle_manifold_max_width
            manifold_min_w = self.middle_manifold_min_width
            dist_l = self.middle_dist_len
            rib_t = self.middle_rib_thickness
            dist_p = self.middle_dist_pattern
            dist_r = self.middle_dist_rate

        dist_inlet_x = aa_x_min - dist_l
        dist_outlet_x = aa_x_max + dist_l

        trunks = []

        # 1. LEFT TRUNK (Inlet) - inner corners connect directly to nearest electrode corners
        in_bl_inner = (dist_inlet_x, aa_y_min)
        in_tl_inner = (dist_inlet_x, aa_y_max)

        if not inlet_taper_top:
            in_bl_outer = (dist_inlet_x - manifold_max_w, aa_y_min)
            in_tl_outer = (dist_inlet_x - manifold_min_w, aa_y_max)
        else:
            in_bl_outer = (dist_inlet_x - manifold_min_w, aa_y_min)
            in_tl_outer = (dist_inlet_x - manifold_max_w, aa_y_max)

        # Connect port to nearest manifold point via tangent line, and to far end point (offset by min width)
        # to create a large direct cut from the orthogonal inlet port to the electrode area.
        funnel_p1 = in_tl_outer
        funnel_p2 = in_bl_outer

        trunks.append({'type': 'polygon', 'points': [in_bl_inner, in_tl_inner, in_tl_outer, in_bl_outer]})

        try:
            t_upper, _ = _get_tangent_points(inlet_port, self.port_radius, funnel_p1)
            _, t_lower = _get_tangent_points(inlet_port, self.port_radius, funnel_p2)
            trunks.append({'type': 'polygon', 'points': [t_upper, funnel_p1, funnel_p2, t_lower, inlet_port]})
        except ValueError:
            trunks.append({'type': 'polygon', 'points': [inlet_port, funnel_p1, funnel_p2]})

        # 2. RIGHT TRUNK (Outlet) - inner corners connect directly to nearest electrode corners
        out_bl_inner = (dist_outlet_x, aa_y_min)
        out_tl_inner = (dist_outlet_x, aa_y_max)

        if outlet_taper_top:
            out_tl_outer = (dist_outlet_x + manifold_max_w, aa_y_max)
            out_bl_outer = (dist_outlet_x + manifold_min_w, aa_y_min)
        else:
            out_tl_outer = (dist_outlet_x + manifold_min_w, aa_y_max)
            out_bl_outer = (dist_outlet_x + manifold_max_w, aa_y_min)

        # Connect port to nearest manifold point via tangent line, and to far end point (offset by min width)
        funnel_out_p1 = out_bl_outer
        funnel_out_p2 = out_tl_outer

        trunks.append({'type': 'polygon', 'points': [out_bl_inner, out_tl_inner, out_tl_outer, out_bl_outer]})

        try:
            t_lower, _ = _get_tangent_points(outlet_port, self.port_radius, funnel_out_p1)
            _, t_upper = _get_tangent_points(outlet_port, self.port_radius, funnel_out_p2)
            trunks.append({'type': 'polygon', 'points': [t_lower, funnel_out_p1, funnel_out_p2, t_upper, outlet_port]})
        except ValueError:
            trunks.append({'type': 'polygon', 'points': [outlet_port, funnel_out_p1, funnel_out_p2]})

        # Horizontal distribution fingers
        fingers = []
        gaps_ascending = self._distribution_gaps(
            self.electrode_y, rib_t, dist_p, dist_r, stream=chamber_type
        )
        gaps_descending = list(reversed(gaps_ascending))

        current_y = aa_y_min
        finger_w = (aa_x_min + 1.0) - dist_inlet_x
        finger_cx = dist_inlet_x + finger_w / 2
        gaps_in = gaps_ascending if not inlet_taper_top else gaps_descending
        for h in gaps_in:
            current_y += rib_t
            cy = current_y + h / 2
            fingers.append({'type': 'rectangle', 'cx': finger_cx, 'cy': cy, 'w': finger_w, 'h': h})
            current_y += h

        current_y = aa_y_min
        finger_w = dist_outlet_x - (aa_x_max - 1.0)
        finger_cx = dist_outlet_x - finger_w / 2
        gaps_out = gaps_descending if outlet_taper_top else gaps_ascending
        for h in gaps_out:
            current_y += rib_t
            cy = current_y + h / 2
            fingers.append({'type': 'rectangle', 'cx': finger_cx, 'cy': cy, 'w': finger_w, 'h': h})
            current_y += h

        return fingers, trunks

    def _build_middle_channels_sketch(self, chamber_type="middle") -> Sketch:
        fingers, trunks = self.get_middle_layout(chamber_type=chamber_type)
        with BuildSketch() as sketch:
            for item in fingers + trunks:
                if item['type'] == 'rectangle':
                    with Locations((item['cx'], item['cy'])):
                        Rectangle(item['w'], item['h'])
                elif item['type'] == 'polygon':
                    Polygon(item['points'])
                elif item['type'] == 'circle':
                    with Locations((item['cx'], item['cy'])):
                        Circle(item['r'])
        return sketch.sketch

    def _create_barb_fitting(self) -> Part:
        """Generates a solid hose barb."""
        with BuildPart() as b:
            Cylinder(radius=self.barb_stem_radius, height=self.barb_total_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
            barb_section_h = self.barb_total_height * 0.7
            single_barb_h = barb_section_h / self.barb_count
            start_z = self.barb_total_height - barb_section_h
            for i in range(self.barb_count):
                z_pos = start_z + (i * single_barb_h)
                with Locations((0, 0, z_pos)):
                    Cone(bottom_radius=self.barb_outer_radius, top_radius=self.barb_stem_radius, height=single_barb_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return b.part

    # ==========================================================================
    # GEOMETRY GENERATORS
    # ==========================================================================

    @geometry_step("Compute Wireframe Layout", variables=["plate_x", "plate_y", "electrode_x", "electrode_y", "manifold_type", "trunk_geometry", "rib_thickness"])
    def get_wireframe_layout(self) -> dict:
        aa_x_min, aa_x_max = (self.plate_x - self.electrode_x) / 2, (self.plate_x + self.electrode_x) / 2
        aa_y_min, aa_y_max = (self.plate_y - self.electrode_y) / 2, (self.plate_y + self.electrode_y) / 2
        dist_inlet_y, dist_outlet_y = aa_y_min - self.dist_len, aa_y_max + self.dist_len

        gaps_ascending = self._distribution_gaps(
            self.electrode_x, self.rib_thickness, self.dist_pattern, self.dist_rate, stream="electrode"
        )
        gaps_descending = list(reversed(gaps_ascending))

        pattern = self._get_pattern()
        pattern.validate(
            rib_thickness=self.rib_thickness, 
            serpentine_amplitude=self.serpentine_amplitude,
            serpentine_bends=self.serpentine_bends,
            distribution_length=self.dist_len,
            tiled_shape=self.tiled_shape,
            tiled_width=self.tiled_width,
            tiled_height=self.tiled_height,
            tiled_overlap=self.tiled_overlap
        )

        fingers_layout = pattern.get_fingers_layout(
            gaps_ascending=gaps_ascending, gaps_descending=gaps_descending,
            aa_x_min=aa_x_min, aa_x_max=aa_x_max,
            aa_y_min=aa_y_min, aa_y_max=aa_y_max,
            dist_inlet_y=dist_inlet_y, dist_outlet_y=dist_outlet_y,
            rib_thickness=self.rib_thickness,
            serpentine_amplitude=self.serpentine_amplitude,
            serpentine_bends=self.serpentine_bends,
            tiled_shape=self.tiled_shape,
            tiled_width=self.tiled_width,
            tiled_height=self.tiled_height,
            tiled_overlap=self.tiled_overlap,
            branching_factor=self.branching_factor,
            max_depth=self.max_depth,
            min_final_gap=self.min_final_gap,
            width_rule=self.width_rule,
            branch_angle=self.branch_angle,
            branch_position_ratio=self.branch_position_ratio,
            root_mode=self.root_mode,
            inlet_coords=self.inlet_coords,
            outlet_coords=self.outlet_coords,
            manifold_max_width=self.manifold_max_width
        )
        trunk_layout = pattern.get_trunk_layout(
            aa_x_min=aa_x_min, aa_x_max=aa_x_max,
            dist_inlet_y=dist_inlet_y, dist_outlet_y=dist_outlet_y,
            manifold_min_width=self.manifold_min_width, manifold_max_width=self.manifold_max_width,
            inlet_coords=self.inlet_coords, outlet_coords=self.outlet_coords,
            port_radius=self.port_radius,
            trunk_geometry=self.trunk_geometry,
            serpentine_trunk_channel_width=self.serpentine_trunk_channel_width,
            serpentine_trunk_total_length=self.serpentine_trunk_total_length
        )
        
        wf_data = {
            "plate_x": self.plate_x,
            "plate_y": self.plate_y,
            "bolts": self._build_bolt_locations(),
            "bolt_dia": self.bolt_dia,
            "ports": self.all_port_coords,
            "primary_ports": self.primary_port_coords,
            "orthogonal_ports": self.orthogonal_port_coords,
            "cell_architecture": self.cell_architecture,
            "port_dia": self.port_dia,
            "cc_port_dia": self.cc_port_bore_diameter,
            "ep_offset_x": self.endplate_x_offset,
            "ep_offset_y": self.endplate_y_offset,
            "cc_offset_x": self.cc_x_offset,
            "cc_offset_y": self.cc_y_offset,
            "g_offset_x": self.gasket_x_offset,
            "g_offset_y": self.gasket_y_offset,
            "cc_tab_length": self.cc_tab_length,
            "cc_tab_width": self.cc_tab_width,
            "cc_tab_offset_y": self.plate_y / (self.bolts_per_side + 1),
            "electrode": {
                "cx": self.plate_x / 2,
                "cy": self.plate_y / 2,
                "w": self.electrode_x,
                "h": self.electrode_y
            },
            "fingers": fingers_layout,
            "trunks": trunk_layout
        }
        if self.cell_architecture in ("fcdi_3", "fcdi_4"):
            mid_fingers, mid_trunks = self.get_middle_layout(chamber_type="middle")
            wf_data["fingers_middle"] = mid_fingers
            wf_data["trunks_middle"] = mid_trunks
            if self.cell_architecture == "fcdi_4":
                dil_fingers, dil_trunks = self.get_middle_layout(chamber_type="diluate")
                wf_data["fingers_diluate"] = dil_fingers
                wf_data["trunks_diluate"] = dil_trunks
        return wf_data

    @geometry_step("Generate Flow Frame", variables=["plate_x", "plate_y", "electrode_gap", "electrode_x", "electrode_y", "manifold_wall_thickness", "manifold_channel_depth", "fillet_ratio", "bolt_dia", "port_dia"])
    def generate_flow_frame(self) -> Part:
        plate_fillet = min(self.plate_x, self.plate_y) * self.fillet_ratio
        with BuildSketch() as base_rect:
            Rectangle(self.plate_x, self.plate_y, align=(Align.MIN, Align.MIN))
            fillet(base_rect.vertices(), radius=plate_fillet)

        with BuildSketch() as through_holes:
            with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
            with Locations(self.all_port_coords): Circle(self.port_dia / 2)
            with Locations((self.plate_x/2, self.plate_y/2)): Rectangle(self.electrode_x, self.electrode_y)

        channel_sketch = self._build_channels_sketch()

        with BuildPart() as part:
            if self.manifold_wall_thickness > 0:
                extrude(base_rect.sketch, amount=self.electrode_gap - self.manifold_wall_thickness)
                extrude(channel_sketch, amount=self.manifold_channel_depth, mode=Mode.SUBTRACT)
                extrude(base_rect.sketch, amount=-self.manifold_wall_thickness)
            else:
                extrude(base_rect.sketch, amount=self.electrode_gap)
                extrude(channel_sketch, amount=self.electrode_gap, mode=Mode.SUBTRACT)
            with Locations((0,0,0)):
                extrude(through_holes.sketch, amount=self.electrode_gap, both=True, mode=Mode.SUBTRACT)
        return part.part

    @geometry_step("Generate Middle Flow Frame", variables=["plate_x", "plate_y", "middle_gap", "electrode_x", "electrode_y", "fillet_ratio", "bolt_dia", "port_dia"])
    def generate_middle_flow_frame(self, chamber_type="middle") -> Part:
        thickness = self.middle_gap
        plate_fillet = min(self.plate_x, self.plate_y) * self.fillet_ratio
        with BuildSketch() as base_rect:
            Rectangle(self.plate_x, self.plate_y, align=(Align.MIN, Align.MIN))
            fillet(base_rect.vertices(), radius=plate_fillet)

        with BuildSketch() as through_holes:
            with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
            with Locations(self.all_port_coords): Circle(self.port_dia / 2)
            with Locations((self.plate_x / 2, self.plate_y / 2)): Rectangle(self.electrode_x, self.electrode_y)

        channel_sketch = self._build_middle_channels_sketch(chamber_type=chamber_type)

        with BuildPart() as part:
            if self.manifold_wall_thickness > 0:
                channel_depth = thickness - (self.manifold_wall_thickness * 2)
                extrude(base_rect.sketch, amount=thickness - self.manifold_wall_thickness)
                extrude(channel_sketch, amount=channel_depth, mode=Mode.SUBTRACT)
                extrude(base_rect.sketch, amount=-self.manifold_wall_thickness)
            else:
                extrude(base_rect.sketch, amount=thickness)
                extrude(channel_sketch, amount=thickness, mode=Mode.SUBTRACT)
            with Locations((0, 0, 0)):
                extrude(through_holes.sketch, amount=thickness, both=True, mode=Mode.SUBTRACT)
        return part.part

    @geometry_step("Generate Flow Field Domain", variables=["plate_x", "plate_y", "electrode_gap", "electrode_x", "electrode_y", "manifold_channel_depth", "manifold_wall_thickness", "port_dia"])
    def generate_flow_field(self) -> Part:
        channel_sketch = self._build_channels_sketch()
        with BuildSketch() as wetted_areas:
            with Locations([self.inlet_coords, self.outlet_coords]): Circle(self.port_dia / 2)
            with Locations((self.plate_x/2, self.plate_y/2)): Rectangle(self.electrode_x, self.electrode_y)
        with BuildPart() as part:
            extrude(channel_sketch, amount=self.manifold_channel_depth)
            extrude(wetted_areas.sketch.moved(Location((0, 0, -self.manifold_wall_thickness))), amount=self.electrode_gap)
        return part.part

    @geometry_step("Generate Middle Flow Field Domain", variables=["plate_x", "plate_y", "middle_gap", "electrode_x", "electrode_y", "port_dia"])
    def generate_middle_flow_field(self, chamber_type="middle") -> Part:
        channel_sketch = self._build_middle_channels_sketch(chamber_type=chamber_type)
        active_ports = [self.orthogonal_inlet_coords, self.orthogonal_outlet_coords] if chamber_type != "diluate" else self.orthogonal_dummy_coords
        with BuildSketch() as wetted_areas:
            with Locations(active_ports): Circle(self.port_dia / 2)
            with Locations((self.plate_x / 2, self.plate_y / 2)): Rectangle(self.electrode_x, self.electrode_y)
        with BuildPart() as part:
            extrude(channel_sketch, amount=self.middle_gap)
            extrude(wetted_areas.sketch, amount=self.middle_gap)
        return part.part

    @geometry_step("Generate Bipolar Current Collector 2D Sketch", variables=["plate_x", "plate_y", "fillet_ratio", "bolt_dia", "cc_port_bore_diameter"])
    def generate_bipolar_current_collector(self) -> Sketch:
        plate_fillet = min(self.plate_x, self.plate_y) * self.fillet_ratio
        with BuildSketch() as sketch:
            with Locations((self.plate_x/2, self.plate_y/2)): Rectangle(self.plate_x, self.plate_y)
            fillet(sketch.vertices(), radius=plate_fillet)
            with BuildSketch(mode=Mode.SUBTRACT):
                with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
                with Locations(self.all_port_coords): Circle(self.cc_port_bore_diameter / 2)
        return sketch.sketch

    @geometry_step("Generate Bipolar Current Collector Part (3D)", variables=["plate_x", "plate_y"])
    def generate_bipolar_current_collector_part(self) -> Part:
        profile = self.generate_bipolar_current_collector()
        with BuildPart() as part: extrude(profile, amount=3.0)
        return part.part

    @geometry_step("Generate Separator 2D Sketch", variables=["plate_x", "plate_y", "fillet_ratio", "bolt_dia", "port_dia"])
    def generate_separator(self) -> Sketch:
        plate_fillet = min(self.plate_x, self.plate_y) * self.fillet_ratio
        with BuildSketch() as sketch:
            with Locations((self.plate_x/2, self.plate_y/2)): Rectangle(self.plate_x, self.plate_y)
            fillet(sketch.vertices(), radius=plate_fillet)
            with BuildSketch(mode=Mode.SUBTRACT):
                with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
                with Locations(self.all_port_coords): Circle(self.port_dia / 2)
        return sketch.sketch

    @geometry_step("Generate Separator Part (3D)", variables=["plate_x", "plate_y"])
    def generate_separator_part(self) -> Part:
        profile = self.generate_separator()
        with BuildPart() as part: extrude(profile, amount=0.1)
        return part.part

    @geometry_step("Generate End Plate 2D Sketch", variables=["plate_x", "plate_y", "endplate_x_offset", "endplate_y_offset", "fillet_ratio", "bolt_dia", "port_dia"])
    def generate_end_plate_sketch(self) -> Sketch:
        fillet_r = min(self.plate_x + self.endplate_x_offset, self.plate_y + self.endplate_y_offset) * self.fillet_ratio
        with BuildSketch() as sketch:
            with Locations((self.plate_x/2, self.plate_y/2)):
                Rectangle(self.plate_x + self.endplate_x_offset, self.plate_y + self.endplate_y_offset)
            fillet(sketch.vertices(), radius=fillet_r)
            with BuildSketch(mode=Mode.SUBTRACT):
                with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
                with Locations(self.all_port_coords): Circle(self.port_dia / 2)
        return sketch.sketch

    @geometry_step("Generate End Plate Flat", variables=["thickness", "endplate_z"])
    def generate_end_plate(self, thickness=12.0) -> Part:
        profile = self.generate_end_plate_sketch()
        with BuildPart() as part: extrude(profile, amount=thickness)
        return part.part

    @geometry_step("Generate End Plate Barbed", variables=["plate_x", "plate_y", "endplate_x_offset", "endplate_y_offset", "fillet_ratio", "bolt_dia", "barb_inner_radius", "barb_total_height", "thickness"])
    def generate_end_plate_with_barbs(self, thickness=12.0) -> Part:
        fillet_r = min(self.plate_x + self.endplate_x_offset, self.plate_y + self.endplate_y_offset) * self.fillet_ratio
        
        top_port_locs = [
            (self.plate_x * self.port_inset, self.plate_y * (1 - self.port_inset)),
            (self.plate_x * (1 - self.port_inset), self.plate_y * (1 - self.port_inset))
        ]
        if self.cell_architecture in ("fcdi_3", "fcdi_4"):
            barbed_port_locs = top_port_locs + [
                self.orthogonal_dummy_coords[0],
                self.orthogonal_outlet_coords
            ]
        else:
            barbed_port_locs = top_port_locs

        with BuildPart() as solid_plate:
            with BuildSketch() as base_rect:
                with Locations((self.plate_x/2, self.plate_y/2)):
                    Rectangle(self.plate_x + self.endplate_x_offset, self.plate_y + self.endplate_y_offset)
                fillet(base_rect.vertices(), radius=fillet_r)
            extrude(base_rect.sketch, amount=thickness)

            barb_geometry = self._create_barb_fitting()
            with Locations(Location((0,0, thickness))):
                with Locations(barbed_port_locs): add(barb_geometry)

            base_edges = [
                e for e in solid_plate.edges().filter_by(GeomType.CIRCLE) 
                if math.isclose(e.center().Z, thickness, abs_tol=1e-3)
            ]
            if base_edges: fillet(base_edges, radius=self.barb_base_fillet)

            cut_depth = thickness + self.barb_total_height + 5.0
            with BuildSketch() as holes_sketch:
                with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
                # Cut through-holes for the barbed ports; the others are solid caps
                with Locations(barbed_port_locs): Circle(self.barb_inner_radius)
                    
            extrude(holes_sketch.sketch, amount=cut_depth, both=True, mode=Mode.SUBTRACT)

        return solid_plate.part

    @geometry_step("Generate Gasket 2D Sketch", variables=["plate_x", "plate_y", "gasket_x_offset", "gasket_y_offset", "fillet_ratio", "bolt_dia", "port_dia", "electrode_x", "electrode_y"])
    def generate_gasket(self) -> Sketch:
        fillet_r = min(self.plate_x + self.gasket_x_offset, self.plate_y + self.gasket_y_offset) * self.fillet_ratio
        with BuildSketch() as sketch:
            with Locations((self.plate_x/2, self.plate_y/2)):
                Rectangle(self.plate_x + self.gasket_x_offset, self.plate_y + self.gasket_y_offset)
            fillet(sketch.vertices(), radius=fillet_r)
            with BuildSketch(mode=Mode.SUBTRACT):
                with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
                with Locations(self.all_port_coords): Circle(self.port_dia / 2)
                with Locations((self.plate_x/2, self.plate_y/2)): Rectangle(self.electrode_x, self.electrode_y)
        return sketch.sketch

    @geometry_step("Generate Gasket Part (3D)", variables=["plate_x", "plate_y"])
    def generate_gasket_part(self) -> Part:
        profile = self.generate_gasket()
        with BuildPart() as part: extrude(profile, amount=1.0)
        return part.part

    @geometry_step("Generate Current Collector 2D Sketch", variables=["plate_x", "plate_y", "cc_x_offset", "cc_y_offset", "fillet_ratio", "bolts_per_side", "cc_tab_length", "cc_tab_width", "bolt_dia", "cc_port_bore_diameter", "cc_tab_hole_radius"])
    def generate_current_collector(self) -> Sketch:
        fillet_r = min(self.plate_x + self.cc_x_offset, self.plate_y + self.cc_y_offset) * self.fillet_ratio
        tab_offset_y = self.plate_y / (self.bolts_per_side + 1)
        base_cx, base_cy = self.plate_x/2, self.plate_y/2
        tab_cx = (self.plate_x + self.cc_x_offset/2) + self.cc_tab_length/2
        tab_cy = base_cy + tab_offset_y
        
        with BuildSketch() as sketch:
            with Locations((base_cx, base_cy)): Rectangle(self.plate_x + self.cc_x_offset, self.plate_y + self.cc_y_offset)
            with Locations((tab_cx, tab_cy)): Rectangle(self.cc_tab_length, self.cc_tab_width)
            fillet(sketch.vertices(), radius=fillet_r)
            with BuildSketch(mode=Mode.SUBTRACT):
                with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
                with Locations(self.all_port_coords): Circle(self.cc_port_bore_diameter / 2)
                with Locations((tab_cx, tab_cy)): Circle(self.cc_tab_hole_radius)
        return sketch.sketch

    @geometry_step("Generate Current Collector Part (3D)", variables=["plate_x", "plate_y"])
    def generate_current_collector_part(self) -> Part:
        profile = self.generate_current_collector()
        with BuildPart() as part: extrude(profile, amount=2.0)
        return part.part

    @geometry_step("Generate Grommet 2D Sketch", variables=["grommet_outer_diameter", "grommet_fit_tolerance", "port_dia"])
    def generate_grommet(self) -> Sketch:
        with BuildSketch() as sketch:
            Circle((self.grommet_outer_diameter - self.grommet_fit_tolerance) / 2)
            with BuildSketch(mode=Mode.SUBTRACT):
                Circle(self.port_dia / 2)
        return sketch.sketch

    @geometry_step("Generate Grommet 3D Part", variables=["thickness", "electrode_gap"])
    def generate_grommet_part(self, thickness: float = None) -> Part:
        if thickness is None:
            thickness = self.electrode_gap
        profile = self.generate_grommet()
        with BuildPart() as part:
            extrude(profile, amount=thickness)
        return part.part