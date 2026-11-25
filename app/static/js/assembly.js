// The stacking order of a cell, bottom to top. The 3D viewer, the parts list and
// the build guide all read this one sequence.

export const PARTS = {
    end_plate:          { label: 'End plate',                  plural: 'End plates',                 color: '#4a525e', file: 'end_plate.stl' },
    endplate_cc:        { label: 'Current collector',          plural: 'Current collectors',         color: '#b87333', file: 'endplate_cc.stl', grommets: true },
    bipolar_cc:         { label: 'Bipolar plate',              plural: 'Bipolar plates',             color: '#8a9099', file: 'bipolar_cc.stl', grommets: true },
    gasket:             { label: 'Gasket',                     plural: 'Gaskets',                    color: '#34383e', file: 'gasket.stl' },
    flow_frame:         { label: 'Electrode flow frame',       plural: 'Electrode flow frames',      color: '#c9ccd1', file: 'flow_frame.stl' },
    flow_frame_middle:  { label: 'Middle flow frame',          plural: 'Middle flow frames',         color: '#6fc7bc', file: 'flow_frame_middle.stl' },
    flow_frame_diluate: { label: 'Diluate flow frame',         plural: 'Diluate flow frames',        color: '#a9d08a', file: 'flow_frame_diluate.stl' },
    separator:          { label: 'Separator',                  plural: 'Separators',                 color: '#cfc59a', file: 'separator.stl' },
    separator_aem:      { label: 'Anion exchange membrane',    plural: 'Anion exchange membranes',   color: '#a78bca', file: 'separator.stl' },
    separator_cem:      { label: 'Cation exchange membrane',   plural: 'Cation exchange membranes',  color: '#e3a564', file: 'separator.stl' },
    grommet:            { label: 'Grommet',                    plural: 'Grommets',                   color: '#9b8fb0', file: 'grommet.stl' },
};

/** Nominal layer thickness (mm) for the wireframe preview, before real parts exist. */
export function nominalThickness(kind, v) {
    switch (kind) {
        case 'end_plate': return v.endplate_z;
        case 'endplate_cc': return 2;
        case 'bipolar_cc': return 3;
        case 'gasket': return 1;
        case 'flow_frame': return v.electrode_gap;
        case 'flow_frame_middle':
        case 'flow_frame_diluate': return v.middle_gap;
        default: return 0.3;
    }
}

const GASKET = 'Place a gasket, lining up its bolt and port holes.';

export function assemblySequence(v) {
    const arch = v.cell_architecture;
    const cells = Math.max(1, Math.round(v.num_cells || 1));
    const pairs = Math.max(1, Math.round(v.middle_chamber_pairs || 1));
    const seq = [];
    const add = (kind, title, desc, extra = {}) => seq.push({ kind, title, desc, ...extra });

    add('end_plate', 'Bottom end plate',
        'Lay the bottom end plate flat and push the bolts up through its holes. A nut under each bolt holds it in place while you stack.',
        { rotX: true });
    add('endplate_cc', 'Bottom current collector',
        'Place the current collector over the bolts with its tab pointing out.',
        { grommets: true, grommetText: 'Press a grommet into each port hole of the collector so it sits flush. If the collector is laminated with graphite foil, fold the foil into the hole first so it cannot peel back in service.' });
    add('gasket', 'Gasket', GASKET);

    for (let c = 1; c <= cells; c++) {
        const cellTag = cells > 1 ? `Cell ${c}: ` : '';
        const parallel = c > 1 ? ' It is fed in parallel with the first cell through the same ports.' : '';
        add('flow_frame', `${cellTag}anode flow frame`,
            `Place the anode flow frame and fit the electrode (for example graphite felt) into its window. Diagonally opposite ports carry the anolyte; the other two pass the catholyte straight through.${parallel}`,
            { cell: c });
        add('gasket', `${cellTag}gasket`, GASKET, { cell: c });

        if (arch === 'fcdi_3') {
            add('separator_aem', `${cellTag}anion exchange membrane`, 'Lay the anion exchange membrane (AEM) flat and free of wrinkles.', { cell: c });
            add('gasket', `${cellTag}gasket`, GASKET, { cell: c });
            add('flow_frame_middle', `${cellTag}middle flow frame`,
                'Place the middle flow frame. Its channels run sideways to the side ports, so the stream being desalinated crosses the cell at right angles to the electrode streams.',
                { cell: c });
            add('gasket', `${cellTag}gasket`, GASKET, { cell: c });
            add('separator_cem', `${cellTag}cation exchange membrane`, 'Lay the cation exchange membrane (CEM) flat and free of wrinkles.', { cell: c });
            add('gasket', `${cellTag}gasket`, GASKET, { cell: c });
        } else if (arch === 'fcdi_4') {
            for (let p = 1; p <= pairs; p++) {
                const pairTag = pairs > 1 ? ` (pair ${p})` : '';
                add('separator_aem', `${cellTag}AEM${pairTag}`, 'Lay the anion exchange membrane flat and free of wrinkles.', { cell: c });
                add('gasket', `${cellTag}gasket`, GASKET, { cell: c });
                add('flow_frame_middle', `${cellTag}concentrate frame${pairTag}`,
                    'Place the concentrate flow frame. Its channels run sideways to one pair of side ports.', { cell: c });
                add('gasket', `${cellTag}gasket`, GASKET, { cell: c });
                add('separator_cem', `${cellTag}CEM${pairTag}`, 'Lay the cation exchange membrane flat and free of wrinkles.', { cell: c });
                add('gasket', `${cellTag}gasket`, GASKET, { cell: c });
                add('flow_frame_diluate', `${cellTag}diluate frame${pairTag}`,
                    'Place the diluate flow frame. It is mirrored left to right so its channels reach the other pair of side ports.',
                    { cell: c, flipX: true });
                add('gasket', `${cellTag}gasket`, GASKET, { cell: c });
            }
        } else {
            add('separator', `${cellTag}separator`,
                'Lay the separator flat and free of wrinkles. Very thin membranes (under about 25 µm) are easier to handle wet: wet it with electrolyte and press the edges flat against the gasket.',
                { cell: c });
            add('gasket', `${cellTag}gasket`, GASKET, { cell: c });
        }

        add('flow_frame', `${cellTag}cathode flow frame`,
            `Place the cathode flow frame and its electrode. It is the same part as the anode frame, flipped over, so its channels join the other diagonal pair of ports and the two electrolytes never meet.${parallel}`,
            { cell: c, flipY: true });
        add('gasket', `${cellTag}gasket`, GASKET, { cell: c });

        if (c < cells) {
            add('bipolar_cc', `Bipolar plate ${c}`,
                'Place the bipolar plate. It separates this cell from the next and carries current between them.',
                { grommets: true, grommetText: 'Press a grommet into each port hole of the bipolar plate, folding any graphite foil into the hole first.' });
            add('gasket', 'Gasket', GASKET);
        }
    }

    add('endplate_cc', 'Top current collector',
        'Place the top current collector, flipped over so its tab lines up with the bottom one.',
        { flipY: true, grommets: true, grommetText: 'Press a grommet into each port hole of the top collector.' });
    add('end_plate', 'Top end plate',
        v.use_hose_barbs
            ? 'Place the top end plate over the bolts with the hose barbs facing up.'
            : 'Place the top end plate over the bolts.');

    return seq.map((item, index) => ({ ...item, index, ...PARTS[item.kind], kindLabel: PARTS[item.kind].label }));
}

/** {kind: count} for the parts in a sequence. */
export function partCounts(seq) {
    const counts = {};
    for (const item of seq) counts[item.kind] = (counts[item.kind] || 0) + 1;
    return counts;
}
