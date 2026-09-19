import math
from typing import Tuple, List, Union, Literal
from build123d import *
from ocp_vscode import *
from app.manifold_patterns import PATTERNS
from app.geometry_exceptions import geometry_step, GeometryStepError

class FlowCellGenerator:
    """
    A parametric generator for flow battery cell components.
    """

    def __init__(
        self,
        plate_x: float = 200.0,
        plate_y: float = 200.0,
        plate_z_flow: float = 1.0, 
        electrode_x: float = 130.0,
        electrode_y: float = 130.0,
        manifold_wall_thickness: float = 0.0,
        manifold_max_width: float = 15,
        manifold_min_width: float = 10.0,
        distribution_length: float = 0.0,
        distribution_growth_rate: float = 0.05,
        rib_thickness: float = 1.0,
        distribution_pattern: str = "exp",
        manifold_type: str = "straight",
        serpentine_amplitude: float = 2.0,
        serpentine_bends: int = 4,
        tiled_shape: str = "diamond",
        tiled_width: float = 3.0,
        tiled_height: float = 3.0,
        tiled_overlap: float = 0.5,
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
        barb_base_fillet: float = 3.0
    ):
        self.plate_x = plate_x
        self.plate_y = plate_y
        self.plate_z_flow = plate_z_flow
        self.electrode_x = electrode_x
        self.electrode_y = electrode_y
        self.manifold_wall_thickness = manifold_wall_thickness
        self.manifold_channel_depth = plate_z_flow - (manifold_wall_thickness * 2)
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
        self.all_port_coords = self.dummy_coords + [self.inlet_coords, self.outlet_coords]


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

    def _build_bolt_locations(self) -> List[Tuple[float, float]]:
        boltX = [self.plate_x / (self.bolts_per_side + 1) * i for i in range(1, self.bolts_per_side + 1)]
        boltY = [self.plate_y / (self.bolts_per_side + 1) * i for i in range(1, self.bolts_per_side + 1)]
        return ([(x, 0) for x in boltX] + [(x, self.plate_y) for x in boltX] + 
                [(0, y) for y in boltY] + [(self.plate_x, y) for y in boltY])

    def _build_channels_sketch(self) -> Sketch:
        aa_x_min, aa_x_max = (self.plate_x - self.electrode_x) / 2, (self.plate_x + self.electrode_x) / 2
        aa_y_min, aa_y_max = (self.plate_y - self.electrode_y) / 2, (self.plate_y + self.electrode_y) / 2
        dist_inlet_y, dist_outlet_y = aa_y_min - self.dist_len, aa_y_max + self.dist_len

        _, _, _, gaps_ascending = self._layout_rectangles(
            self.electrode_x, rect_width=self.rib_thickness, growth=self.dist_pattern, rate=self.dist_rate
        )
        gaps_descending = list(reversed(gaps_ascending))

        pattern_cls = PATTERNS.get(self.manifold_type, PATTERNS["straight"])
        pattern = pattern_cls()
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

    def get_wireframe_layout(self) -> dict:
        aa_x_min, aa_x_max = (self.plate_x - self.electrode_x) / 2, (self.plate_x + self.electrode_x) / 2
        aa_y_min, aa_y_max = (self.plate_y - self.electrode_y) / 2, (self.plate_y + self.electrode_y) / 2
        dist_inlet_y, dist_outlet_y = aa_y_min - self.dist_len, aa_y_max + self.dist_len

        _, _, _, gaps_ascending = self._layout_rectangles(
            self.electrode_x, rect_width=self.rib_thickness, growth=self.dist_pattern, rate=self.dist_rate
        )
        gaps_descending = list(reversed(gaps_ascending))

        pattern_cls = PATTERNS.get(self.manifold_type, PATTERNS["straight"])
        pattern = pattern_cls()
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
        
        return {
            "plate_x": self.plate_x,
            "plate_y": self.plate_y,
            "bolts": self._build_bolt_locations(),
            "bolt_dia": self.bolt_dia,
            "ports": self.all_port_coords,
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

    @geometry_step("Generate Flow Frame", variables=["plate_x", "plate_y", "plate_z_flow", "electrode_x", "electrode_y", "manifold_wall_thickness", "manifold_channel_depth", "fillet_ratio", "bolt_dia", "port_dia"])
    def generate_flow_frame(self) -> Part:
        plate_fillet = min(self.plate_x, self.plate_y) * self.fillet_ratio
        with BuildSketch() as base_rect:
            Rectangle(self.plate_x, self.plate_y, align=(Align.MIN, Align.MIN))
            fillet(base_rect.vertices(), radius=plate_fillet)

        with BuildSketch() as through_holes:
            with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
            with Locations(self.dummy_coords + [self.inlet_coords, self.outlet_coords]): Circle(self.port_dia / 2)
            with Locations((self.plate_x/2, self.plate_y/2)): Rectangle(self.electrode_x, self.electrode_y)

        channel_sketch = self._build_channels_sketch()

        with BuildPart() as part:
            if self.manifold_wall_thickness > 0:
                extrude(base_rect.sketch, amount=self.plate_z_flow - self.manifold_wall_thickness)
                extrude(channel_sketch, amount=self.manifold_channel_depth, mode=Mode.SUBTRACT)
                extrude(base_rect.sketch, amount=-self.manifold_wall_thickness)
            else:
                extrude(base_rect.sketch, amount=self.plate_z_flow)
                extrude(channel_sketch, amount=self.plate_z_flow, mode=Mode.SUBTRACT)
            with Locations((0,0,0)):
                extrude(through_holes.sketch, amount=self.plate_z_flow, both=True, mode=Mode.SUBTRACT)
        return part.part

    @geometry_step("Generate Flow Field Domain", variables=["plate_x", "plate_y", "plate_z_flow", "electrode_x", "electrode_y", "manifold_channel_depth", "manifold_wall_thickness", "port_dia"])
    def generate_flow_field(self) -> Part:
        channel_sketch = self._build_channels_sketch()
        with BuildSketch() as wetted_areas:
            with Locations([self.inlet_coords, self.outlet_coords]): Circle(self.port_dia / 2)
            with Locations((self.plate_x/2, self.plate_y/2)): Rectangle(self.electrode_x, self.electrode_y)
        with BuildPart() as part:
            extrude(channel_sketch, amount=self.manifold_channel_depth)
            extrude(wetted_areas.sketch.moved(Location((0, 0, -self.manifold_wall_thickness))), amount=self.plate_z_flow)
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
                with Locations(self.dummy_coords + [self.inlet_coords, self.outlet_coords]): Circle(self.port_dia / 2)
        return sketch.sketch

    @geometry_step("Generate End Plate Flat", variables=["thickness", "endplate_z"])
    def generate_end_plate(self, thickness=12.0) -> Part:
        profile = self.generate_end_plate_sketch()
        with BuildPart() as part: extrude(profile, amount=thickness)
        return part.part

    @geometry_step("Generate End Plate Barbed", variables=["plate_x", "plate_y", "endplate_x_offset", "endplate_y_offset", "fillet_ratio", "bolt_dia", "barb_inner_radius", "barb_total_height", "thickness"])
    def generate_end_plate_with_barbs(self, thickness=12.0) -> Part:
        fillet_r = min(self.plate_x + self.endplate_x_offset, self.plate_y + self.endplate_y_offset) * self.fillet_ratio
        
        # We only want barbs/holes on the two "Top" ports
        top_port_locs = [
            (self.plate_x * self.port_inset, self.plate_y * (1 - self.port_inset)),
            (self.plate_x * (1 - self.port_inset), self.plate_y * (1 - self.port_inset))
        ]

        with BuildPart() as solid_plate:
            with BuildSketch() as base_rect:
                with Locations((self.plate_x/2, self.plate_y/2)):
                    Rectangle(self.plate_x + self.endplate_x_offset, self.plate_y + self.endplate_y_offset)
                fillet(base_rect.vertices(), radius=fillet_r)
            extrude(base_rect.sketch, amount=thickness)

            barb_geometry = self._create_barb_fitting()
            with Locations(Location((0,0, thickness))):
                with Locations(top_port_locs): add(barb_geometry)

            base_edges = [
                e for e in solid_plate.edges().filter_by(GeomType.CIRCLE) 
                if math.isclose(e.center().Z, thickness, abs_tol=1e-3)
            ]
            if base_edges: fillet(base_edges, radius=self.barb_base_fillet)

            cut_depth = thickness + self.barb_total_height + 5.0
            with BuildSketch() as holes_sketch:
                with Locations(self._build_bolt_locations()): Circle(self.bolt_dia / 2)
                # Only cut through-holes for the barbed ports; the others are solid caps
                with Locations(top_port_locs): Circle(self.barb_inner_radius)
                    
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
                with Locations(self.dummy_coords + [self.inlet_coords, self.outlet_coords]): Circle(self.port_dia / 2)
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

    @geometry_step("Generate Grommet 3D Part", variables=["thickness", "plate_z_flow"])
    def generate_grommet_part(self, thickness: float = None) -> Part:
        if thickness is None:
            thickness = self.plate_z_flow
        profile = self.generate_grommet()
        with BuildPart() as part:
            extrude(profile, amount=thickness)
        return part.part