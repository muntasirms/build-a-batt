import math
from typing import Tuple, List, Union, Literal
from build123d import *
from ocp_vscode import *

class FlowCellGenerator:
    """
    A parametric generator for flow battery cell components.
    
    This class consolidates geometry generation for flow frames, flow fields,
    end plates, gaskets, and current collectors using build123d.
    """

    def __init__(
        self,
        # Plate Dimensions
        plate_x: float = 200.0,
        plate_y: float = 200.0,
        plate_z_flow: float = 1.0, # Default thickness for flow plates
        
        # Active Area
        electrode_x: float = 130.0,
        electrode_y: float = 130.0,
        
        # Manifolds & Channels
        manifold_wall_thickness: float = 0.0,
        manifold_max_width: float = 15,
        manifold_min_width: float = 10.0,
        distribution_length: float = 0.0,
        distribution_growth_rate: float = 0.05,
        rib_thickness: float = 1.0,
        distribution_pattern: str = "exp",
        
        # Ports
        liquid_port_diameter: float = 10.0,
        port_inset_ratio: float = 0.125,

        # Current Collector Port Grommets (corrosion isolation — see Issue #1)
        # The grommet is a non-conductive annulus that lines each through-port
        # bore on the conductive current collector plates ONLY, so bulk
        # electrolyte never contacts bare current-collector metal at a
        # pass-through port. Inner diameter of the grommet is fixed to
        # `liquid_port_diameter` (flow path is unaffected); outer diameter is
        # this new parameter. The current collector's own bore is then sized
        # slightly smaller than the grommet OD for a press (interference) fit.
        grommet_outer_diameter: float = 18.0,
        grommet_fit_tolerance: float = 0.25,  # current collector bore = grommet_outer_diameter + this value
        
        # Mechanical (Bolts)
        bolts_per_side: int = 3,
        bolt_diameter: float = 6.3,
        
        # Fabrication
        fillet_ratio: float = 0.04
    ):
        # Store parameters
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
        
        self.port_dia = liquid_port_diameter
        self.port_radius = liquid_port_diameter / 2
        self.port_inset = port_inset_ratio

        # Grommet / current-collector bore sizing
        self.grommet_outer_diameter = grommet_outer_diameter
        self.grommet_fit_tolerance = grommet_fit_tolerance
        if self.grommet_outer_diameter <= self.port_dia:
            raise ValueError(
                "grommet_outer_diameter must be greater than liquid_port_diameter "
                f"(got grommet_outer_diameter={self.grommet_outer_diameter}, "
                f"liquid_port_diameter={self.port_dia})"
            )
        # Diameter of the through-hole cut into the current collector plates.
        # Sized smaller than the grommet OD by grommet_fit_tolerance so the
        # grommet is press-fit into the current collector bore.
        self.cc_port_bore_diameter = self.grommet_outer_diameter + self.grommet_fit_tolerance
        
        self.bolts_per_side = bolts_per_side
        self.bolt_dia = bolt_diameter
        self.fillet_ratio = fillet_ratio

        # Derived coordinates (calculated once)
        self.inlet_coords = (plate_x * self.port_inset, plate_y * self.port_inset)
        self.outlet_coords = (plate_x * (1 - self.port_inset), plate_y * (1 - self.port_inset))
        self.dummy_coords = [
            (plate_x * self.port_inset, plate_y * (1 - self.port_inset)),
            (plate_x * (1 - self.port_inset), plate_y * self.port_inset)
        ]
        # All four through-port locations on the current collector plates
        # (the two active ports plus the two pass-through/"dummy" ports).
        self.all_port_coords = self.dummy_coords + [self.inlet_coords, self.outlet_coords]

    # ==========================================================================
    # HELPER METHODS (Static)
    # ==========================================================================

    @staticmethod
    def _get_tangent_points(circle_center, radius, target_point):
        cx, cy = circle_center
        px, py = target_point
        dx, dy = px - cx, py - cy
        dist = math.hypot(dx, dy)
        
        if dist < radius: 
            raise ValueError("Target point is inside the circle")

        angle_to_p = math.atan2(dy, dx)
        offset_angle = math.acos(radius / dist)
        
        p1 = (cx + radius * math.cos(angle_to_p + offset_angle), cy + radius * math.sin(angle_to_p + offset_angle))
        p2 = (cx + radius * math.cos(angle_to_p - offset_angle), cy + radius * math.sin(angle_to_p - offset_angle))
        return p1, p2

    @staticmethod
    def _layout_rectangles(Ltotal, rect_width, growth="exp", rate=0.2, lead_margin=None, trail_margin=None, min_first_gap=2, max_gap=None):
        if lead_margin is None or trail_margin is None:
            lead_margin = rect_width * 2
            trail_margin = -rect_width * 3

        Luse = Ltotal - lead_margin - trail_margin
        if Luse <= 0 or rect_width <= 0: 
            return [], 0, 0.0, []
        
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
        bestN = 0
        best_s0 = 0.0
        
        for N in range(N_theoretical_max, 1, -1):
            num_gaps = N - 1
            length_solids = N * rect_width
            length_fluid = Luse - length_solids
            if length_fluid <= 0: continue
            total_weight = calculate_sum_weights(num_gaps)
            if total_weight <= 0: continue
            s0 = length_fluid / total_weight
            s_last = s0 * f(num_gaps - 1)

            actual_min_gap = min(s0, s_last)
            actual_max_gap = max(s0, s_last)

            if actual_min_gap >= min_first_gap:
                if max_gap is not None and actual_max_gap > max_gap:
                    continue 
                bestN = N
                best_s0 = s0
                break

        if bestN == 0: return [], 0, 0.0, []

        gaps = [best_s0 * f(i) for i in range(bestN - 1)]
        positions = []
        x = lead_margin
        for j in range(bestN):
            positions.append(x)
            x += rect_width
            if j < bestN - 1:
                x += gaps[j]
                
        return positions, bestN, best_s0, gaps

    # ==========================================================================
    # INTERNAL BUILDERS
    # ==========================================================================

    def _build_bolt_locations(self) -> List[Tuple[float, float]]:
        """Generates coordinate list for perimeter bolts."""
        boltX = [self.plate_x / (self.bolts_per_side + 1) * i for i in range(1, self.bolts_per_side + 1)]
        boltY = [self.plate_y / (self.bolts_per_side + 1) * i for i in range(1, self.bolts_per_side + 1)]
        return (
            [(x, 0) for x in boltX] + 
            [(x, self.plate_y) for x in boltX] + 
            [(0, y) for y in boltY] + 
            [(self.plate_x, y) for y in boltY]
        )

    def _build_channels_sketch(self) -> Sketch:
        """Generates the flow distribution channels and manifold shapes."""
        aa_x_min = (self.plate_x - self.electrode_x) / 2
        aa_x_max = aa_x_min + self.electrode_x
        aa_y_min = (self.plate_y - self.electrode_y) / 2
        aa_y_max = aa_y_min + self.electrode_y

        dist_inlet_y = aa_y_min - self.dist_len
        dist_outlet_y = aa_y_max + self.dist_len

        _, _, _, gaps_ascending = self._layout_rectangles(
            self.electrode_x, rect_width=self.rib_thickness, 
            growth=self.dist_pattern, rate=self.dist_rate
        )
        gaps_descending = list(reversed(gaps_ascending))

        with BuildSketch() as sketch:
            # 1. Inlet Fingers (Bottom)
            current_x = aa_x_min
            finger_h = (aa_y_min + 1.0) - dist_inlet_y
            finger_cy = dist_inlet_y + finger_h/2
            for width in gaps_ascending:
                current_x += self.rib_thickness
                cx = current_x + width/2
                with Locations((cx, finger_cy)):
                    Rectangle(width, finger_h)
                current_x += width

            # 2. Outlet Fingers (Top)
            current_x = aa_x_min
            finger_h = dist_outlet_y - (aa_y_max - 1.0)
            finger_cy = dist_outlet_y - finger_h/2
            for width in gaps_descending:
                current_x += self.rib_thickness
                cx = current_x + width/2
                with Locations((cx, finger_cy)):
                    Rectangle(width, finger_h)
                current_x += width

            # 3. Inlet Manifold
            in_tl, in_tr = (aa_x_min, dist_inlet_y), (aa_x_max, dist_inlet_y)
            in_br, in_bl = (aa_x_max, dist_inlet_y - self.manifold_min_width), (aa_x_min, dist_inlet_y - self.manifold_max_width)
            
            with BuildLine(): Polyline([in_tl, in_tr, in_br, in_bl, in_tl])
            make_face()
            
            t_upper, _ = self._get_tangent_points(self.inlet_coords, self.port_radius, in_tl)
            _, t_lower = self._get_tangent_points(self.inlet_coords, self.port_radius, in_bl)
            with BuildLine(): 
                Polyline([t_upper, in_tl, in_bl, t_lower])
                Polyline([t_lower, self.inlet_coords, t_upper])
            make_face()

            # 4. Outlet Manifold
            out_bl, out_br = (aa_x_min, dist_outlet_y), (aa_x_max, dist_outlet_y)
            out_tr, out_tl = (aa_x_max, dist_outlet_y + self.manifold_max_width), (aa_x_min, dist_outlet_y + self.manifold_min_width)

            with BuildLine(): Polyline([out_bl, out_br, out_tr, out_tl, out_bl])
            make_face()

            t_lower, _ = self._get_tangent_points(self.outlet_coords, self.port_radius, out_br)
            _, t_upper = self._get_tangent_points(self.outlet_coords, self.port_radius, out_tr)
            with BuildLine():
                Polyline([t_lower, out_br, out_tr, t_upper])
                Polyline([t_upper, self.outlet_coords, t_lower])
            make_face()
            
        return sketch.sketch

    # ==========================================================================
    # GEOMETRY GENERATORS
    # ==========================================================================

    def generate_flow_frame(self) -> Part:
        """
        Generates the Flow Frame (Open Center, patterned manifold design).
        STL/STEP export for additive manufacturing.
        """
        # 1. Base Plate
        plate_fillet = min(self.plate_x, self.plate_y) * self.fillet_ratio
        with BuildSketch() as base_rect:
            Rectangle(self.plate_x, self.plate_y, align=(Align.MIN, Align.MIN))
            fillet(base_rect.vertices(), radius=plate_fillet)

        # 2. Through Holes (Bolts, Ports, Electrode Void)
        with BuildSketch() as through_holes:
            with Locations(self._build_bolt_locations()):
                Circle(self.bolt_dia / 2)
            with Locations(self.dummy_coords + [self.inlet_coords, self.outlet_coords]):
                Circle(self.port_dia / 2)
            with Locations((self.plate_x/2, self.plate_y/2)):
                Rectangle(self.electrode_x, self.electrode_y)

        # 3. Channels
        channel_sketch = self._build_channels_sketch()

        with BuildPart() as part:
            # if manifold_wall_thickness > 0, we do a multi-step build to create the manifold walls and channel depth
            if self.manifold_wall_thickness > 0:
                # Main Plate Extrusion
                extrude(base_rect.sketch, amount=self.plate_z_flow - self.manifold_wall_thickness)
                # Cut Channels
                extrude(channel_sketch, amount=self.manifold_channel_depth, mode=Mode.SUBTRACT)
                # Bottom Cap
                extrude(base_rect.sketch, amount=-self.manifold_wall_thickness)
            # if manifold_wall_thickness is 0, we can extrude the channels directly to the full depth in one step
            else:
                # Main Plate Extrusion
                extrude(base_rect.sketch, amount=self.plate_z_flow)
                # Cut Channel manifold at full depth (i.e. no walls on the flow plate - assuming pressed gasket or separate manifold piece)
                extrude(channel_sketch, amount=self.plate_z_flow, mode=Mode.SUBTRACT)
            # Cut All Holes
            with Locations((0,0,0)):
                extrude(through_holes.sketch, amount=self.plate_z_flow, both=True, mode=Mode.SUBTRACT)
        
        part.label = "FlowFrame"
        return part.part

    def generate_bipolar_current_collector(self) -> Sketch:
        """
        Generates a 2D Bipolar Current Collector profile.
        
        This represents a solid backing plate with bolt and port holes,
        but NO flow channels or active area cutout.

        Port holes (the four through-ports shared with the rest of the
        stack) are cut at `cc_port_bore_diameter`, NOT `liquid_port_diameter`
        — this is sized to press-fit a non-conductive grommet (see
        `generate_grommet`), so bulk electrolyte never contacts bare
        current-collector metal at a pass-through port (corrosion isolation,
        see Issue #1 in the project changelog). Bolt holes are unaffected.
        
        Output: Sketch (for SVG export)
        """
        plate_fillet = min(self.plate_x, self.plate_y) * self.fillet_ratio
        
        with BuildSketch() as sketch:
            # 1. Base Plate
            with Locations((self.plate_x/2, self.plate_y/2)):
                Rectangle(self.plate_x, self.plate_y)
            fillet(sketch.vertices(), radius=plate_fillet)
            
            # 2. Cutouts (Bolts + Ports ONLY)
            with BuildSketch(mode=Mode.SUBTRACT):
                with Locations(self._build_bolt_locations()):
                    Circle(self.bolt_dia / 2)
                # Port bores sized for grommet press-fit, not the bare liquid
                # port diameter — see grommet sizing note above.
                with Locations(self.all_port_coords):
                    Circle(self.cc_port_bore_diameter / 2)
        
        return sketch.sketch

    def generate_flow_field(self) -> Part:
        """
        Generates the Flow Field (negative of the Flow Frame for fluid dynamics simulations).
        STL/STEP export for simulation.
        """
        # 1. Channels Sketch (Ribs & Manifolds)
        channel_sketch = self._build_channels_sketch()

        # 2. "Through Holes" Sketch (Ports + Central Electrode Block)
        # Note: In the provided script logic, bolts/dummy holes were commented out.
        # We only include the wetted areas (Ports + Active Area).
        with BuildSketch() as wetted_areas:
            # Inlet/Outlet Ports
            with Locations([self.inlet_coords, self.outlet_coords]):
                Circle(self.port_dia / 2)
            # Central Electrode Block
            with Locations((self.plate_x/2, self.plate_y/2)):
                Rectangle(self.electrode_x, self.electrode_y)

        with BuildPart() as part:
            # Build Step 1: Extrude Channels (Positive)
            extrude(channel_sketch, amount=self.manifold_channel_depth)

            # Build Step 2: Extrude Central Block & Ports (Positive)
            # Moved down by manifold_wall_thickness, then extruded by plate_z
            extrude(
                wetted_areas.sketch.moved(Location((0, 0, -self.manifold_wall_thickness))), 
                amount=self.plate_z_flow
            )

        part.label = "FlowField_FluidDomain"
        return part.part

    def generate_end_plate_sketch(self, offset_x=20.0, offset_y=20.0) -> Sketch:
        """
        Script 3 (2D Component): Generates the profile for the structural end olate. 
        SVG export prior to extrusion for sheet cutting.
        """
        fillet_r = min(self.plate_x + offset_x, self.plate_y + offset_y) * self.fillet_ratio
        
        with BuildSketch() as sketch:
            # Base (Larger than flow plate)
            with Locations((self.plate_x/2, self.plate_y/2)):
                Rectangle(self.plate_x + offset_x, self.plate_y + offset_y)
            fillet(sketch.vertices(), radius=fillet_r)
            
            # Subtractions (Bolts aligned to original plate dims)
            with BuildSketch(mode=Mode.SUBTRACT):
                with Locations(self._build_bolt_locations()):
                    Circle(self.bolt_dia / 2)
                with Locations(self.dummy_coords + [self.inlet_coords, self.outlet_coords]):
                    Circle(self.port_dia / 2)
        
        return sketch.sketch

    def generate_end_plate(self, thickness=12.0, offset_x=20.0, offset_y=20.0) -> Part:
        """
        Script 3 (3D Component): Generates the structural End Plate.
        STEP export if additively manufacturing
        """
        profile = self.generate_end_plate_sketch(offset_x, offset_y)
        with BuildPart() as part:
            extrude(profile, amount=thickness)
        
        part.label = "EndPlate"
        return part.part

    def generate_gasket(self, offset_x=0.0, offset_y=0.0) -> Sketch:
        """
        Script 4: Generates the Gasket cutout profile.
        SVG export for sheet cutting.
        """
        fillet_r = min(self.plate_x + offset_x, self.plate_y + offset_y) * self.fillet_ratio
        
        with BuildSketch() as sketch:
            # Base
            with Locations((self.plate_x/2, self.plate_y/2)):
                Rectangle(self.plate_x + offset_x, self.plate_y + offset_y)
            fillet(sketch.vertices(), radius=fillet_r)
            
            # Cutouts (Bolts + Ports + Active Area)
            with BuildSketch(mode=Mode.SUBTRACT):
                with Locations(self._build_bolt_locations()):
                    Circle(self.bolt_dia / 2)
                with Locations(self.dummy_coords + [self.inlet_coords, self.outlet_coords]):
                    Circle(self.port_dia / 2)
                with Locations((self.plate_x/2, self.plate_y/2)):
                    Rectangle(self.electrode_x, self.electrode_y)
                    
        return sketch.sketch

    def generate_current_collector(
        self, 
        offset_x=0.0, 
        offset_y=0.0,
        tab_length=50.0,
        tab_width=30.0,
        tab_hole_radius=4.15
    ) -> Sketch:
        """
        Script 5/6: Generates the endplate Current Collector/Busbar profile including bolt terminals.
        SVG export for sheet cutting.

        Port holes are cut at `cc_port_bore_diameter` (grommet press-fit
        sizing), matching `generate_bipolar_current_collector` — this is a
        current collector layer, so it gets the same corrosion-isolation
        treatment. Bolt holes and the tab hole are unaffected.
        """
        fillet_r = min(self.plate_x + offset_x, self.plate_y + offset_y) * self.fillet_ratio
        tab_offset_y = self.plate_y / (self.bolts_per_side + 1)
        
        # Derived Centers
        base_cx, base_cy = self.plate_x/2, self.plate_y/2
        tab_cx = (self.plate_x + offset_x/2) + tab_length/2
        tab_cy = base_cy + tab_offset_y
        
        with BuildSketch() as sketch:
            # 1. Main Body + Tab (Fused)
            with Locations((base_cx, base_cy)):
                Rectangle(self.plate_x + offset_x, self.plate_y + offset_y)
            with Locations((tab_cx, tab_cy)):
                Rectangle(tab_length, tab_width)
            
            # Fillet outer corners
            fillet(sketch.vertices(), radius=fillet_r)
            
            # 2. Cutouts
            with BuildSketch(mode=Mode.SUBTRACT):
                # Bolts
                with Locations(self._build_bolt_locations()):
                    Circle(self.bolt_dia / 2)
                # Ports — grommet press-fit sizing, see class docstring note
                with Locations(self.all_port_coords):
                    Circle(self.cc_port_bore_diameter / 2)
                # Tab Hole
                with Locations((tab_cx, tab_cy)):
                    Circle(tab_hole_radius)
        
        return sketch.sketch

    def generate_grommet(self) -> Sketch:
        """
        Generates a single port grommet profile: a non-conductive annulus
        that presses into a current collector port bore so bulk electrolyte
        never contacts bare current-collector metal (corrosion isolation,
        Issue #1).

        Inner diameter = liquid_port_diameter (flow path unaffected).
        Outer diameter = grommet_outer_diameter.
        Designed to press-fit into the `cc_port_bore_diameter` holes cut by
        `generate_bipolar_current_collector` / `generate_current_collector`
        (outer diameter exceeds that bore by `grommet_fit_tolerance`).

        One grommet is needed per through-port, per current-collector layer
        (i.e. 4 per bipolar plate, 4 per endplate current collector) — this
        method returns the profile for one; the caller is responsible for
        patterning/multiplying as needed for nesting/export layout.

        Output: Sketch (for DXF export, sheet-cut flat pattern)
        """
        with BuildSketch() as sketch:
            Circle(self.grommet_outer_diameter / 2)
            with BuildSketch(mode=Mode.SUBTRACT):
                Circle(self.port_dia / 2)

        return sketch.sketch

    def generate_grommet_part(self, thickness: float = None) -> Part:
        """
        Generates the 3D grommet part (extruded annulus) for STL export or
        visualization. See `generate_grommet` for the 2D profile and sizing
        rationale.

        Args:
            thickness: extrusion height (mm). Defaults to `plate_z_flow`
                (matches the depth of the current collector bore it presses
                into). Pass an explicit value if the grommet should sit
                flush/flanged differently than the plate thickness.
        """
        if thickness is None:
            thickness = self.plate_z_flow

        profile = self.generate_grommet()
        with BuildPart() as part:
            extrude(profile, amount=thickness)

        part.label = "Grommet"
        return part.part

# ==============================================================================
# EXAMPLE USAGE
# ==============================================================================
if __name__ == "__main__":
    # 1. Initialize Generator with Default Parameters
    gen = FlowCellGenerator()

    # 2. Generate Parts
    print("Generating geometry...")
    
    # Script 1: Flow Frame (3D)
    flow_frame = gen.generate_flow_frame()
    # Script 2: Flow Field fluid domain(3D)
    flow_frame_fluid_domain = gen.generate_flow_field() # fluid domain

    # Script 3: End Plate (3D + 2D)
    end_plate_3d = gen.generate_end_plate(thickness=10.0)
    end_plate_2d = gen.generate_end_plate_sketch() # For SVG
    # Script 4: Gasket (2D)
    gasket = gen.generate_gasket()
    # Script 5: endplate Current Collector (2D)
    endplate_cc = gen.generate_current_collector()
    # Script 6: Bipolar Current Collector (2D)
    bipolar_cc = gen.generate_bipolar_current_collector()
    # Script 7: Port Grommet (2D + 3D) — corrosion isolation, Issue #1
    grommet_2d = gen.generate_grommet()
    grommet_3d = gen.generate_grommet_part()

    parts = [flow_frame, flow_frame_fluid_domain, end_plate_3d, end_plate_2d, gasket, endplate_cc, bipolar_cc, grommet_2d, grommet_3d]

    # 3. Visualization
    # show_all() # OCP VSCode viewer
    set_port(3939)

    # for part in parts:
    #     show(part, port=3939)
    #     input("Press Enter to continue to show other parts...")
    
    print("Geometry generation complete.")
    
    # 4. Exports (Uncomment to run)
    # print("Exporting files...")
    
    # export_stl(flow_frame, "FlowFrame.stl")
    # # export_step(flow_field, "FlowField.step")
    # export_stl(end_plate_3d, "EndPlate.stl")
    export_stl(grommet_3d, "Grommet.stl")

    for part, label in zip([gasket, endplate_cc, bipolar_cc, end_plate_2d, grommet_2d], ['gasket200', 'endplate_cc200', 'bipolar_cc200', 'endplate200', 'grommet']):
        exporter = ExportDXF()
        exporter.add_shape(part)
        exporter.write(f"{label}2.dxf")

    print("Done.")