# Data dictionary

## Source and transformation

Observed transaction records come from Daqing Chen, *Online Retail II* (2012), UCI Machine Learning Repository, DOI 10.24432/C5CG6D, CC BY 4.0. Both official worksheets are read. SHA-256 is verified. First exclusion reason is recorded in this order: cancelled/missing invoice, invalid/non-positive quantity or price, nonstandard product code, invalid timestamp. Only digit-based merchandise codes (five digits plus up to three letters) are retained; this deliberately excludes many non-stock charges but may omit genuine products. Repeated invoice-SKU records are combined by sum of positive units. The earliest observed timestamp represents each invoice; original row order gives a deterministic, non-optimised sequence proxy. This is not a recorded picker route.

## SQLite schema

| Table | Fields | Meaning |
|---|---|---|
| orders | invoice (PK), ordered_at | Historical invoice ID and earliest timestamp |
| products | sku (PK), description | Public stock code and first retained description (or Unknown) |
| order_lines | invoice + sku (composite PK), quantity, first_row | Accepted items, aggregated positive quantity and first source row |
| metadata | key, value | Source checksum, split date, row reconciliation (JSON values) |
| simulation_results | invoice + slotting + routing (composite PK), date, order_lines, units, pick_faces, distance_m, estimated_seconds | Simulated route metrics for each policy |
No customer IDs or personal addresses retained. Unit prices are used for quality filtering but not persisted.

## Model

- **Grid:** 26 x 43 cells, each 1.5 metres wide; rack footprints at fixed cells, horizontal cross-aisles and vertical aisles. Start/dispatch and packing at the lower end. Four cardinal moves; no passing through racks.
- **Pick face:** accessible grid cell adjacent to rack, assumed 18 bin-level SKU positions (multiple shelving levels). No actual SKU dimensions, weight, stock volume or floor-plan calibration.
- **Storage:** all training SKUs ranked by invoice frequency. Initial footprint is shared. Demand slotting allocates closest combined dock-and-pack distance first; random assignment shuffles the same initial slots. Reserve cells are shared; later novel SKU assigned its next reserve slot in chronological first-occurrence order.
- **Order sequencing:** source invoice first-occurrence sequence versus greedy nearest available pick face measured by exact grid shortest distance. Repeated same-face picks are consolidated. Nearest-neighbour does not guarantee a globally shortest multi-stop route.
- **Routing:** independent A* using Manhattan distance and Dijkstra with unit-cost four-way steps. Both find equal path lengths in the matched benchmark. The batch evaluator caches BFS-equivalent shortest distances on the static graph.
- **Active time:** distance / modelled speed + 2.5 seconds per unit + 9 seconds per distinct face + 30 fixed seconds per order. Multi-unit picking time is linear by assumption.
- **Estimated labour equivalent:** difference in modelled active time x assumed AED/hour. No actual payroll reduction, robot fleet capacity, throughput SLA, capital expenditure, travel congestion, or net ROI is known.
- **Disruption demonstration:** one cell on a planned leg is blocked during route playback, and a new route is computed from the actual current position. This is a demonstration, not a real warehouse safety system.

## Reproducibility

Dates before 2010-12-01 train the initial assignment; all later orders are replayed. The data include new SKUs in the later period; no future demand frequency influences initial assignment. Instant availability of new SKUs is an explicit assumption, and no replenishment costs are simulated.

All four policies use identical held-out invoices. Day-block resampling uses 1,000 draws and fixed random seed, giving a descriptive paired sampling interval, not causal proof. Three random assignments with a fixed nearest-stop policy reveal sensitivity to an arbitrary storage baseline. A separate 180-pair shortest-path benchmark verifies equal costs and records computation time; timing can change with different machines.
