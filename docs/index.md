# Welcome to Build a Batt

This platform is designed to make flow battery prototyping faster, more accessible, and fully adaptable to whatever materials and manufacturing capabilities you have on hand.

## Philosophy & Vision

The core ethos of the Build a Batt project is rooted in adaptability, openness, and manufacturing reality:

- **Fully Open Source**: Accessible to researchers, hobbyists, and commercial developers without proprietary lock-in.
- **Code as Design**: We believe in fully scripted, parameterized design. By defining geometries in Python rather than static GUI CAD software, we allow for seamless design modifications based on material availability and manufacturing limits.
- **Transparent Versioning**: Code-based CAD allows for robust version control, meaning contributions, forks, and design evolutions are highly visible and collaborative (even if it sacrifices traditional CAD UX).
- **Modular Architecture**: Bring your own manifold! The flow-through electrode manifold patterning is entirely modular, allowing you to easily plug in new coordinate-based routing strategies.
- **Physics-Informed Design**: Part of the long-term vision is allowing for physics-informed manifold design that automatically adjusts dimensional parameters to align with dimensionless fluid correlations. This drastically hastens prototyping and diagnostics prior to building a full-scale stack.
- **Bridging the Gap**: To bridge the gap between dimensional reality and non-dimensional diagnostics, we provide easy integrations for CFD simulations to estimate balance-of-plant pressure drops and pump head requirements, alongside future electrochemical simulations.
- **Manufacturability First**: While nearly all parts are fully 3D-printable (contingent on chemical compatibility), we heavily prioritize 2D vector file exports (SVG, DXF). This focus empowers rapid, low-cost manufacturability via laser cutters, waterjets, and rolling die cutters out of flat sheet stock.
