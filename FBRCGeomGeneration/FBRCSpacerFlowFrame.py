import math
from build123d import *
from ocp_vscode import *

# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================

def get_tangent_points(circle_center, radius, target_point):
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

def layout_rectangles(Ltotal, rect_width, growth="exp", rate=0.2, lead_margin=None, trail_margin=None, min_first_gap=2, max_gap=None):
    if lead_margin == None or trail_margin == None:
        lead_margin = rect_width*2
        trail_margin = -rect_width*3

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

# ==============================================================================
# GEOMETRY GENERATOR
# ==============================================================================

def generate_flow_frame(
    plateX=200.0,
    plateY=200.0,
    plateZ=1.0,
    electrodeX=130.0,
    electrodeY=130.0,
    manifoldWallThickness=0.25,
    manifold_max_width=15.0,
    manifold_min_width=10.0,
    distribution_length=10.0,
    distribution_growth_rate=0.05,
    rib_thickness=1.0,
    distribution_pattern="exp",
    liquidPortDiameter=10.0,
    port_inset=0.125,
    boltsPerSide=3,
    boltDiameter=6.6,
    plate_fillet=None,        # Computed if None
    manifoldChannelDepth=None # Computed if None
):
    # --- Dynamic Default Calculations ---
    if plate_fillet is None:
        plate_fillet = min(plateX, plateY) * 0.04
        
    if manifoldChannelDepth is None:
        manifoldChannelDepth = plateZ - manifoldWallThickness * 2

    # Derived Parameters
    port_radius = liquidPortDiameter / 2
    inlet_coords = (plateX * port_inset, plateY * port_inset)
    outlet_coords = (plateX * (1 - port_inset), plateY * (1 - port_inset))
    dummy_coords = [
        (plateX * port_inset, plateY * (1 - port_inset)),
        (plateX * (1 - port_inset), plateY * port_inset)
    ]

    with BuildPart() as flow_plate:
        
        # --- PREP: Calculate Coordinates ---
        aa_x_min = (plateX - electrodeX) / 2
        aa_x_max = aa_x_min + electrodeX
        aa_y_min = (plateY - electrodeY) / 2
        aa_y_max = aa_y_min + electrodeY

        dist_inlet_y = aa_y_min - distribution_length
        dist_outlet_y = aa_y_max + distribution_length

        # Calculate Gaps
        _, _, _, gaps_ascending = layout_rectangles(electrodeX, rect_width=rib_thickness, growth=distribution_pattern, rate=distribution_growth_rate)
        gaps_descending = list(reversed(gaps_ascending))

        # --- SKETCH 1: Through Holes (Bolts, Ports, AND Electrode Void) ---
        with BuildSketch() as through_holes_sketch:
            # 1. Bolts
            boltX = [plateX/(boltsPerSide+1)*i for i in range(1, boltsPerSide+1)]
            boltY = [plateY/(boltsPerSide+1)*i for i in range(1, boltsPerSide+1)]
            b_coords = [(x,0) for x in boltX] + [(x,plateY) for x in boltX] + [(0,y) for y in boltY] + [(plateX,y) for y in boltY]
            with Locations(b_coords):
                Circle(boltDiameter/2)

            # 2. Dummy Holes
            with Locations(dummy_coords):
                Circle(liquidPortDiameter/2)

            # 3. Inlet/Outlet Holes
            with Locations([inlet_coords, outlet_coords]):
                Circle(liquidPortDiameter/2)
                
            # 4. CENTRAL ELECTRODE THROUGH-HOLE
            with Locations((plateX/2, plateY/2)):
                Rectangle(electrodeX, electrodeY)
        
        # --- SKETCH 2: Base Rectangle (for extrusions) ---
        with BuildSketch() as base_rect:
            Rectangle(plateX, plateY, align=(Align.MIN, Align.MIN))
            # Apply chamfer to the corners of the base rectangle
            fillet(base_rect.vertices(), radius=plate_fillet)

        # --- SKETCH 3: Flow Channels (Fingers + Manifolds) ---
        with BuildSketch() as channel_sketch:
            
            # 1. Inlet Distribution Fingers (Bottom)
            current_x = aa_x_min
            finger_h = (aa_y_min + 1.0) - dist_inlet_y
            finger_cy = dist_inlet_y + finger_h/2

            for width in gaps_ascending:
                current_x += rib_thickness
                cx = current_x + width/2
                with Locations((cx, finger_cy)):
                    Rectangle(width, finger_h)
                current_x += width

            # 2. Outlet Distribution Fingers (Top)
            current_x = aa_x_min
            finger_h = dist_outlet_y - (aa_y_max - 1.0)
            finger_cy = dist_outlet_y - finger_h/2

            for width in gaps_descending:
                current_x += rib_thickness
                cx = current_x + width/2
                with Locations((cx, finger_cy)):
                    Rectangle(width, finger_h)
                current_x += width

            # 3. Inlet Manifold
            in_tl, in_tr = (aa_x_min, dist_inlet_y), (aa_x_max, dist_inlet_y)
            in_br, in_bl = (aa_x_max, dist_inlet_y - manifold_min_width), (aa_x_min, dist_inlet_y - manifold_max_width)

            with BuildLine(): Polyline([in_tl, in_tr, in_br, in_bl, in_tl])
            make_face()
            
            t_upper, _ = get_tangent_points(inlet_coords, port_radius, in_tl)
            _, t_lower = get_tangent_points(inlet_coords, port_radius, in_bl)
            with BuildLine(): 
                Polyline([t_upper, in_tl, in_bl, t_lower])
                Polyline([t_lower, inlet_coords, t_upper])
            make_face()

            # 4. Outlet Manifold
            out_bl, out_br = (aa_x_min, dist_outlet_y), (aa_x_max, dist_outlet_y)
            out_tr, out_tl = (aa_x_max, dist_outlet_y + manifold_max_width), (aa_x_min, dist_outlet_y + manifold_min_width)

            with BuildLine(): Polyline([out_bl, out_br, out_tr, out_tl, out_bl])
            make_face()

            t_lower,_ = get_tangent_points(outlet_coords, port_radius, out_br)
            _, t_upper = get_tangent_points(outlet_coords, port_radius, out_tr)
            with BuildLine():
                Polyline([t_lower, out_br, out_tr, t_upper])
                Polyline([t_upper, outlet_coords, t_lower])
            make_face()

        # --- BUILD STEP 1: Main Plate (Top Section) ---
        extrude(base_rect.sketch, amount=plateZ - manifoldWallThickness)
        
        # --- BUILD STEP 2: Cut Channels ---
        extrude(channel_sketch.sketch, amount=manifoldChannelDepth, mode=Mode.SUBTRACT)

        # --- BUILD STEP 3: Bottom Cap ---
        extrude(base_rect.sketch, amount=-manifoldWallThickness)
        
        # --- BUILD STEP 4: Through Holes ---
        with Locations((0,0,0)):
            extrude(through_holes_sketch.sketch, amount=plateZ, both=True, mode=Mode.SUBTRACT)

    return flow_plate.part

# ==============================================================================
# MAIN EXECUTION
# ==============================================================================
if __name__ == "__main__":
    part = generate_flow_frame()
    show(part)
    export_stl(part, "FBRCFlowFramev5.stl")