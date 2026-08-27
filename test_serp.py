from app.manifold_patterns import SerpentineTrunk

trunk = SerpentineTrunk()
layout = trunk.get_layout(
    aa_x_min=35.0, aa_x_max=165.0,
    dist_inlet_y=-20.0, dist_outlet_y=220.0,
    manifold_min_width=10.0, manifold_max_width=15.0,
    inlet_coords=(0.0, 0.0), outlet_coords=(200.0, 200.0),
    port_radius=5.0,
    serpentine_trunk_channel_width=3.0,
    serpentine_trunk_total_length=300.0
)

import json
print(json.dumps(layout, indent=2))
