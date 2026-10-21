import os
import uuid
import shutil
import json
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from app.generator import FlowCellGenerator
from app.geometry_exceptions import GeometryStepError
from build123d import export_stl, export_step, ExportDXF, extrude

app = FastAPI(title="Build a Batt API")

@app.exception_handler(GeometryStepError)
async def geometry_step_exception_handler(request: Request, exc: GeometryStepError):
    return JSONResponse(
        status_code=422,
        content={
            "status": "geometry_generation_failed",
            "error": {
                "failed_step": exc.failed_step,
                "method": exc.method_name,
                "step_parameters": exc.step_parameters,
                "exact_action": exc.exact_action,
                "exact_parameters": exc.exact_parameters,
                "raw_exception": exc.raw_exception
            }
        },
    )
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Mount MkDocs build output
if os.path.exists("site"):
    app.mount("/docs", StaticFiles(directory="site", html=True), name="docs")

# uvicorn app.main:app --reload

class CellParameters(BaseModel):
    num_cells: int = 1
    cell_architecture: str = "battery"  # "battery", "fcdi_3", "fcdi_4"
    middle_frame_thickness: float = 1.0
    middle_chamber_pairs: int = 1

    # Middle (Stream 3 / Concentrate) Manifold Settings
    middle_manifold_max_width: Optional[float] = None
    middle_manifold_min_width: Optional[float] = None
    middle_distribution_length: Optional[float] = None
    middle_distribution_growth_rate: Optional[float] = None
    middle_rib_thickness: Optional[float] = None
    middle_distribution_pattern: Optional[str] = None
    middle_trunk_geometry: Optional[str] = None

    # Diluate (Stream 4 / Diluent) Manifold Settings
    diluate_manifold_max_width: Optional[float] = None
    diluate_manifold_min_width: Optional[float] = None
    diluate_distribution_length: Optional[float] = None
    diluate_distribution_growth_rate: Optional[float] = None
    diluate_rib_thickness: Optional[float] = None
    diluate_distribution_pattern: Optional[str] = None
    diluate_trunk_geometry: Optional[str] = None
    plate_x: float = 200.0
    plate_y: float = 200.0
    plate_z_flow: float = 1.0
    electrode_x: float = 130.0
    electrode_y: float = 130.0
    manifold_wall_thickness: float = 0.0
    manifold_max_width: float = 15.0
    manifold_min_width: float = 10.0
    distribution_length: float = 0.0
    distribution_growth_rate: float = 0.05
    rib_thickness: float = 1.0
    distribution_pattern: str = "exp"
    # Manifold pattern type: "straight" (standard) or "tiled" (active).
    # NOTE: "serpentine" and "hierarchical_branching" manifold patterns are DEPRECATED and not in use
    # in the current version of the webapp. Retained for backward compatibility with legacy configs.
    manifold_type: str = "straight"
    # [DEPRECATED] Serpentine manifold pattern parameters (distinct from trunk_geometry serpentine):
    serpentine_amplitude: float = 2.0
    serpentine_bends: int = 4
    # Tiled unit cell manifold pattern parameters:
    tiled_shape: str = "diamond"
    tiled_width: float = 3.0
    tiled_height: float = 3.0
    tiled_overlap: float = 0.5
    # [DEPRECATED] Hierarchical branching manifold pattern parameters:
    branching_factor: int = 2
    max_depth: int = 3
    min_final_gap: float = 2.0
    width_rule: str = "area_preserving"
    branch_angle: float = 30.0
    branch_position_ratio: float = 0.8
    root_mode: str = "segment"
    trunk_geometry: str = "trapezoidal"
    serpentine_trunk_channel_width: float = 3.0
    serpentine_trunk_total_length: float = 300.0
    liquid_port_diameter: float = 10.0
    port_inset_ratio: float = 0.125
    grommet_outer_diameter: float = 18.0
    grommet_fit_tolerance: float = 0.25
    bolts_per_side: int = 3
    bolt_diameter: float = 6.3
    fillet_ratio: float = 0.04
    endplate_x_offset: float = 20.0
    endplate_y_offset: float = 20.0
    gasket_x_offset: float = 0.0
    gasket_y_offset: float = 0.0
    current_collector_x_offset: float = 0.0
    current_collector_y_offset: float = 0.0
    current_collector_tab_length: float = 50.0
    current_collector_tab_width: float = 30.0
    current_collector_tab_hole_radius: float = 4.15
    
    endplate_z: float = 12.0
    use_hose_barbs: bool = False
    barb_total_height: float = 20.0
    barb_inner_radius: float = 3.0
    barb_stem_radius: float = 4.5
    barb_outer_radius: float = 6.0
    barb_count: int = 3
    barb_base_fillet: float = 3.0

@app.post("/wireframe")
async def wireframe_layout(params: CellParameters):
    gen = FlowCellGenerator(**params.model_dump())
    layout = gen.get_wireframe_layout()
    return layout

@app.post("/generate")
async def generate_cell(params: CellParameters):
    session_id = str(uuid.uuid4())
    temp_dir = f"/tmp/{session_id}"
    os.makedirs(temp_dir, exist_ok=True)

    gen = FlowCellGenerator(**params.dict())

    flow_frame = gen.generate_flow_frame()
    flow_field = gen.generate_flow_field()
    
    # 1. ALWAYS generate and export the flat end plate for the zip download
    end_plate_flat = gen.generate_end_plate(thickness=params.endplate_z)
    export_step(end_plate_flat, f"{temp_dir}/end_plate_flat.step")
    export_stl(end_plate_flat, f"{temp_dir}/end_plate_flat.stl")
    
    # 2. Handle the Barbed logic
    if params.use_hose_barbs:
        end_plate_barbed = gen.generate_end_plate_with_barbs(thickness=params.endplate_z)
        export_step(end_plate_barbed, f"{temp_dir}/end_plate_barbed.step")
        export_stl(end_plate_barbed, f"{temp_dir}/end_plate_barbed.stl")
        
        # Save a duplicate named "end_plate.stl" so the frontend viewer loads the barbed version
        export_stl(end_plate_barbed, f"{temp_dir}/end_plate.stl")
    else:
        # Save a duplicate named "end_plate.stl" so the frontend viewer loads the flat version
        export_stl(end_plate_flat, f"{temp_dir}/end_plate.stl")
        
    gasket_2d = gen.generate_gasket()
    endplate_cc_2d = gen.generate_current_collector()
    bipolar_cc_2d = gen.generate_bipolar_current_collector()
    separator_2d = gen.generate_separator()
    end_plate_2d = gen.generate_end_plate_sketch()
    grommet_2d = gen.generate_grommet()

    gasket_3d = gen.generate_gasket_part()
    endplate_cc_3d = gen.generate_current_collector_part()
    bipolar_cc_3d = gen.generate_bipolar_current_collector_part()
    separator_3d = gen.generate_separator_part()
    grommet_3d = gen.generate_grommet_part()

    # Export flat STLs for the web viewer
    export_stl(endplate_cc_3d, f"{temp_dir}/endplate_cc.stl")
    export_stl(gasket_3d, f"{temp_dir}/gasket.stl")
    export_stl(flow_frame, f"{temp_dir}/flow_frame.stl")
    export_stl(bipolar_cc_3d, f"{temp_dir}/bipolar_cc.stl")
    export_stl(separator_3d, f"{temp_dir}/separator.stl")
    export_stl(grommet_3d, f"{temp_dir}/grommet.stl")

    # Organize ZIP exports into "part design files" directory
    zip_dir = f"{temp_dir}/part design files"
    os.makedirs(zip_dir, exist_ok=True)

    parts_data = [
        ("gasket", gasket_2d, gasket_3d),
        ("endplate_cc", endplate_cc_2d, endplate_cc_3d),
        ("bipolar_cc", bipolar_cc_2d, bipolar_cc_3d),
        ("separator", separator_2d, separator_3d),
        ("grommet", grommet_2d, grommet_3d),
    ]

    for name, part_2d, part_3d in parts_data:
        part_dir = f"{zip_dir}/{name}"
        os.makedirs(part_dir, exist_ok=True)
        export_stl(part_3d, f"{part_dir}/{name}.stl")
        export_step(part_3d, f"{part_dir}/{name}.step")
        export_dxf = ExportDXF()
        export_dxf.add_shape(part_2d)
        export_dxf.write(f"{part_dir}/{name}.dxf")

    # flow_frame is special (no 2d)
    ff_dir = f"{zip_dir}/flow_frame"
    os.makedirs(ff_dir, exist_ok=True)
    export_stl(flow_frame, f"{ff_dir}/flow_frame.stl")
    export_step(flow_frame, f"{ff_dir}/flow_frame.step")

    # flow_field_fluid_domain
    fffd_dir = f"{zip_dir}/flow_field_fluid_domain"
    os.makedirs(fffd_dir, exist_ok=True)
    export_step(flow_field, f"{fffd_dir}/flow_field_fluid_domain.step")

    # Middle flow frames for FCDI architectures
    exported_files = ["end_plate.stl", "endplate_cc.stl", "gasket.stl", "flow_frame.stl", "bipolar_cc.stl", "separator.stl", "grommet.stl"]
    if params.cell_architecture in ("fcdi_3", "fcdi_4"):
        middle_frame = gen.generate_middle_flow_frame(chamber_type="middle")
        export_stl(middle_frame, f"{temp_dir}/flow_frame_middle.stl")
        mf_dir = f"{zip_dir}/flow_frame_middle"
        os.makedirs(mf_dir, exist_ok=True)
        export_stl(middle_frame, f"{mf_dir}/flow_frame_middle.stl")
        export_step(middle_frame, f"{mf_dir}/flow_frame_middle.step")
        exported_files.append("flow_frame_middle.stl")

        middle_fluid_domain = gen.generate_middle_flow_field(chamber_type="middle")
        export_step(middle_fluid_domain, f"{fffd_dir}/middle_flow_field_fluid_domain.step")

        if params.cell_architecture == "fcdi_4":
            diluate_frame = gen.generate_middle_flow_frame(chamber_type="diluate")
            export_stl(diluate_frame, f"{temp_dir}/flow_frame_diluate.stl")
            dil_dir = f"{zip_dir}/flow_frame_diluate"
            os.makedirs(dil_dir, exist_ok=True)
            export_stl(diluate_frame, f"{dil_dir}/flow_frame_diluate.stl")
            export_step(diluate_frame, f"{dil_dir}/flow_frame_diluate.step")
            exported_files.append("flow_frame_diluate.stl")

            diluate_fluid_domain = gen.generate_middle_flow_field(chamber_type="diluate")
            export_step(diluate_fluid_domain, f"{fffd_dir}/diluate_flow_field_fluid_domain.step")

    # end_plate is special (has flat/barbed variations, and 2d for dxf)
    ep_dir = f"{zip_dir}/end_plate"
    os.makedirs(ep_dir, exist_ok=True)
    export_stl(end_plate_flat, f"{ep_dir}/end_plate_flat.stl")
    export_step(end_plate_flat, f"{ep_dir}/end_plate_flat.step")
    if params.use_hose_barbs:
        export_stl(end_plate_barbed, f"{ep_dir}/end_plate_barbed.stl")
        export_step(end_plate_barbed, f"{ep_dir}/end_plate_barbed.step")
    ep_dxf = ExportDXF()
    ep_dxf.add_shape(end_plate_2d)
    ep_dxf.write(f"{ep_dir}/end_plate.dxf")

    # Export configuration JSON
    with open(f"{zip_dir}/build_parameters.json", "w") as f:
        json.dump(params.dict(), f, indent=4)
        
    # Export Bill of Materials
    if params.cell_architecture == "fcdi_3":
        bom_content = f"""Bill of Materials for {params.num_cells} Cell FCDI (3-Stream) Stack:
- Current Collectors: 2
- Endplates: 2
- Flow Frames (Electrode / Slurry): {2 * params.num_cells}
- Flow Frames (Middle / Desalination): {1 * params.num_cells}
- Total Flow Frames: {3 * params.num_cells}
- Separators (AEM): {params.num_cells}
- Separators (CEM): {params.num_cells}
- Total Separators: {2 * params.num_cells}
- Gaskets: {7 * params.num_cells + 1}
- Graphite Felt: {2 * params.num_cells}
- Grommets: {8 * (params.num_cells + 1)}
"""
    elif params.cell_architecture == "fcdi_4":
        pairs = params.middle_chamber_pairs
        seps = (2 * pairs + 1) * params.num_cells
        gaskets = (4 + 2 * (2 * pairs + 1)) * params.num_cells + 1
        bom_content = f"""Bill of Materials for {params.num_cells} Cell FCDI (4-Stream) Stack ({pairs} middle chamber pair(s) per cell):
- Current Collectors: 2
- Endplates: 2
- Flow Frames (Electrode / Slurry): {2 * params.num_cells}
- Flow Frames (Concentrate): {pairs * params.num_cells}
- Flow Frames (Diluate): {pairs * params.num_cells}
- Total Flow Frames: {(2 + 2 * pairs) * params.num_cells}
- Separators (Ion Exchange Membranes): {seps}
- Gaskets: {gaskets}
- Graphite Felt: {2 * params.num_cells}
- Grommets: {8 * (params.num_cells + 1)}
"""
    else:
        bom_content = f"""Bill of Materials for {params.num_cells} Cell Stack:
- Current Collectors: 2
- Endplates: 2
- Gaskets: {5 * params.num_cells + 1}
- Flow Frames: {2 * params.num_cells}
- Separators: {params.num_cells}
- Graphite Felt: {2 * params.num_cells}
"""
    with open(f"{zip_dir}/BOM.txt", "w") as f:
        f.write(bom_content)

    return {
        "status": "success",
        "session_id": session_id,
        "files": exported_files
    }

@app.get("/download/{session_id}/{filename}")
async def download_file(session_id: str, filename: str):
    file_path = f"/tmp/{session_id}/{filename}"
    if os.path.exists(file_path):
        return FileResponse(file_path)
    return {"error": "File not found"}

@app.get("/download-zip/{session_id}")
async def download_zip(session_id: str):
    dir_path = f"/tmp/{session_id}"
    if not os.path.exists(dir_path):
        return {"error": "Session directory not found"}
    
    zip_base_path = f"/tmp/{session_id}_build_a_batt"
    # Archive just the 'part design files' directory
    shutil.make_archive(zip_base_path, 'zip', dir_path, "part design files")
    return FileResponse(f"{zip_base_path}.zip", media_type="application/zip", filename="Build_a_Batt_Manufacturing_Files.zip")

@app.get("/")
async def root():
    return FileResponse("app/static/index.html")