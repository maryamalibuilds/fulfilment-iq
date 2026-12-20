# Fulfilment IQ | Business case study
## Demand-driven storage and route sequencing

**Decision:** Test demand-based storage with nearest-stop routing before committing to a physical warehouse change.

### Data and scope
- 1,067,371 source transaction rows processed (UCI Online Retail II, two years).
- 1,036,877 positive merchandise lines passed filters; 991,910 aggregated invoice-SKU pairs; 39,516 valid invoices.
- 19,743 training invoices before 1 December 2010; 19,773 later invoices replayed under four policies.
- 4,055 initial SKUs, 652 new SKUs assigned on first appearance to shared reserve slots; 6,904 later orders used only training SKUs. 12,869 later orders included new SKUs, so the instant-reserve assumption is material.
- 26 × 43 cell geometry, 288 pick faces, 18 modelled SKU slots per face. Data describe transactions, not actual shelf locations, picking routes, inventory or operating costs.

### Matched strategy experiment

| Policy | Mean metres/order | P95 metres | Mean active min | Total km |
|---|---:|---:|---:|---:|
| Random storage / invoice order | 729.4 | 2,040.0 | 25.89 | 14,422.8 |
| Random storage / nearest stop | 255.8 | 483.0 | 19.32 | 5,057.1 |
| Demand slotting / invoice order | 597.9 | 1,641.0 | 23.64 | 11,821.3 |
| Demand slotting / nearest stop | 216.7 | 420.0 | 18.34 | 4,284.9 |

Under these assumptions the combined policy reduces modelled travel by **70.29%** relative to random storage and source invoice order (a deliberately simple baseline). The robust, narrower comparison holds nearest-stop sequencing constant: **15.27%** less travel relative to random storage. This is a more defensible measure of the incremental effect of demand-aware slotting.

18,806 orders had shorter modelled journeys, 321 had longer ones and 646 were unchanged. The paired day-block bootstrap 95% descriptive interval around the mean combined-policy reduction was 498.05–526.82 m/order. It does not account for uncertainty in warehouse geometry or human behaviour.

### Random baseline robustness
| Random seed | Random / nearest (metres) | Demand / nearest (metres) | Reduction |
|---|---:|---:|---:|
| 218 | 255.8 | 216.7 | 15.27% |
| 731 | 255.3 | 216.7 | 15.10% |
| 2027 | 256.9 | 216.7 | 15.66% |

### Route search correctness
On 180 matched point-to-point grid pairs, Dijkstra and A* agreed on optimal shortest-path cost. Dijkstra expanded 405.1 nodes on average; A* expanded 77.6. Machine-specific median planning time was 0.486 ms vs 0.091 ms. These are computational comparisons, not evidence that one algorithm makes the physical shortest path shorter.

### Operational model and potential value
Compared with the simple combined baseline, model estimates 10,137.9 km less travel and 2,487.7 hours of active picking time across the historical holdout. At an **assumed** AED 35 per active hour, this equals 87,069 AED of illustrative labour-equivalent time, not a cash saving, not an ROI, and not a UK retailer wage claim. The sensitivity CSV offers three speeds and three rates. Labour deployment, replenishment, route congestion, fleet coordination, capital costs and real stock volumes are not modelled.

### Next decision for a real business
1. Obtain consented, anonymised order histories, actual pick locations, aisle widths, storage capacity and measured baseline pick times from a warehouse.
2. Use the same demand split and warehouse geometry to compare realistic routing against the actual operating baseline.
3. Pilot a small aisle or zone; measure travel distance, pick accuracy, throughput and worker experience before scaling. Include replenishment, inventory availability, implementation cost and safety evaluation.
4. Do not deploy the grid simulator as a robot controller.

**What was contributed:** a reproducible public-data experiment with a local decision-support interface and explicit assumptions. It is a portfolio prototype, not novel scientific research or a proven improvement in a company's operations.

**Source:** Daqing Chen (2012), Online Retail II, UCI Machine Learning Repository, DOI 10.24432/C5CG6D, CC BY 4.0. Data was filtered and aggregated. Source: https://archive.ics.uci.edu/dataset/502/online+retail+ii.
