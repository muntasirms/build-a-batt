import requests

payload = {
    "plate_x": 200, "plate_y": 200, "plate_z_flow": 1.0,
    "electrode_x": 130, "electrode_y": 130,
    "manifold_wall_thickness": 0.0, "manifold_max_width": 15, "manifold_min_width": 10.0,
    "distribution_length": 0.0, "distribution_growth_rate": 0.05,
    "rib_thickness": 1.0, "distribution_pattern": "exp", "manifold_type": "straight",
    "serpentine_amplitude": 2.0, "serpentine_bends": 4,
    "tiled_shape": "diamond", "tiled_width": 3.0, "tiled_height": 3.0, "tiled_overlap": 0.5,
    "liquid_port_diameter": 10.0, "port_inset_ratio": 0.125,
    "grommet_outer_diameter": 18.0, "grommet_fit_tolerance": 0.25,
    "bolts_per_side": 3, "bolt_diameter": 6.3, "fillet_ratio": 0.04,
    "endplate_x_offset": 20.0, "endplate_y_offset": 20.0,
    "gasket_x_offset": 0.0, "gasket_y_offset": 0.0,
    "current_collector_x_offset": 0.0, "current_collector_y_offset": 0.0,
    "current_collector_tab_length": 50.0, "current_collector_tab_width": 30.0,
    "current_collector_tab_hole_radius": 4.15, "endplate_z": 12.0,
    "use_hose_barbs": False, "barb_total_height": 20.0, "barb_inner_radius": 3.0,
    "barb_stem_radius": 4.5, "barb_outer_radius": 6.0, "barb_count": 3, "barb_base_fillet": 3.0
}

response = requests.post("http://127.0.0.1:8000/generate", json=payload)
print(response.status_code)
try:
    print(response.json())
except:
    print(response.text)
