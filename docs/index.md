# Welcome to Build a Batt

This platform is designed to make flow battery prototyping faster, more accessible, and adaptable to whatever materials and manufacturing capabilities you have on hand.

Build a Batt turns one set of dimensions into a complete flow cell stack (end plates, current collectors, gaskets, flow frames and membranes) ready to cut, print and simulate. It covers redox flow batteries and multi-stream flow electrochemical reactors such as flow capacitive deionization.

[Open the designer](/){ .md-button .md-button--primary }
[How the designer works](usage.md){ .md-button }

**Where to go next**

- [Using the designer](usage.md): the Design, Generate and Build stages, and sharing designs.
- [Parameter reference](parameters.md): every field, what it controls, and a link to try it.
- [Design recipes](recipes.md): which fields to change for common goals, and the trade-offs.
- [Fabrication & assembly](build.md): materials, stacking order and assembly tips.
- [Scripting & CLI](scripting.md): the same parameters from Python or the command line.

## Philosophy & Vision

Build a Batt is a project to help people build flow batteries that actually serve them. That means building batteries with practical power output and performance at the forefront, to deliver the promise of distributed, easily manufacturable, and practically performant batteries that anyone can make in their own back yard.  

The core tenets of Build a Batt project are in protyping and building flow cells with practical power output, adaptability to resource and manufacturing constraints, and open source accessibility:

- **Fully Open Source**: All source code for backend cell geometry generation and frontend webapp design are accessible to researchers, hobbyists, and commercial developers without proprietary lock-in and for extensibility to custom projects or future updates.
- **Fully Parameterized Design**: A fully parameterized design allows for easily adjusting parameters to scale up cells from lab prototypes to practically meaningful power output. Defining scripted geometries enables for seamless design modifications and (in progress) automated simulation and optimization .
- **Transparent Versioning**: Code-based CAD allows for version control, meaning contributions, forks, and design evolutions are  visible and collaborative (though it does sacrifice traditional CAD UX).
- **Modular Architecture**: Bring or design your own manifold! The flow-through electrode manifold patterning is modular, allowing multiple combinations of coordinate-based routing strategies. In tandem with the parameterized design, manifold optimization simulations can be easily declared and executed. On that note...
- **Physics-Informed Design**: Part of the long-term vision is allowing for physics-informed manifold and cell design that automatically adjusts dimensional parameters to align with dimensionless fluid or electrochemical correlations. The vision is to drastically hasten prototyping and diagnostics prior to building a full-scale stack (and to validate new empirical/correlative models for electrochemical systems, as has been done for other transport phenomena).
- **Live Performance Estimates**: (In progress) Live estimates of cell pressure drop and expected power output based on the prototyped cell design allows pump and stack sizing estimates to match the application. (In progress) All design files also provide easy integrations for CFD simulations to estimate balance-of-plant pressure drops and pump head requirements, alongside electrochemical simulations/power density estimates.
- **Manufacturability First**: While nearly all parts are fully 3D-printable (contingent on chemical compatibility), we heavily prioritize 2D vector file exports (SVG, DXF). This focus empowers rapid, low-cost manufacturability via laser cutters, waterjets, and rolling die cutters out of flat sheet stock.
