# Fulfilment IQ
### Warehouse optimisation & operational intelligence


A reproducible decision-support prototype that joins **observed retail demand** to a modelled warehouse. Compare storage assignment and order-picking sequence policies on identical out-of-sample invoices, including new SKUs assigned to shared reserve slots when first encountered, then inspect single-order paths and dynamic replanning in a browser.

**Research prototype, not a deployed warehouse product.** The transaction data are historical and real; the warehouse layout, costs, walking speed, storage capacity and outcomes are simulated. Newly observed SKUs are assigned to a shared spare location at first arrival; this assumes instantaneous availability and excludes receiving/replenishment cost. No real operational savings are claimed.

## Interactive demo

**[Launch the live warehouse dashboard](https://maryamalibuilds.github.io/fulfilment-iq/)** · [Business case study (PDF)](docs/CASE_STUDY.pdf)

Explore the analytics dashboard, compare inventory and routing policies, and replay 320 scenarios calculated by the Python simulator. No installation or sign-in is required. The browser preview uses precomputed route results; the full Python application performs route planning and replanning dynamically.

### Dashboard

![Actual operational overview showing simulated picking distances, key performance indicators and model assumptions](docs/screenshots/operational-overview.jpg)

### Route simulator and demand analytics

| Completed route with an aisle obstruction | Historical demand and quality checks |
|---|---|
| ![Actual route simulator with A-star, an obstruction and a completed path](docs/screenshots/route-simulator.jpg) | ![Actual demand analytics showing valid transactions and top SKUs](docs/screenshots/demand-analytics.jpg) |

## Key findings

| Matched scenario (19,773 held-out invoices each) | Modelled travel / order |
|---|---:|
| Random storage + original sequence | 729.4 m |
| Random storage + nearest stop | 255.8 m |
| Demand-based storage + original sequence | 597.9 m |
| Demand-based storage + nearest stop | **216.7 m** |

**15.27% shorter modelled travel** from demand slotting when nearest-stop routing is held fixed; **70.29% shorter modelled travel** compared with a deliberately simple random-placement/original-sequence baseline. Across the four strategies, 79,092 order simulations were completed. [Read the business case study](docs/CASE_STUDY.md) for assumptions, robustness checks, and limitations.

## Run the included results

Requires Python 3.10+. No database installation, dashboard package, API key, subscription, or third-party dependency is needed to launch the precomputed dashboard. Clone or download this repository first. The summary and compressed order results are included; the dashboard automatically decompresses order-level exports to standard CSV.

On macOS, double-click `start.command` (if macOS asks, open Terminal in the extracted directory and run the command below). On Windows, double-click `start.bat`.

```bash
python3 run.py --open
```

Open http://127.0.0.1:8765. Stop the local server with Ctrl+C. If that port is busy, run `python3 run.py --port 8766 --open`. The dashboard is local-only.

- **Overview** compares four policies, trends, sensitivity and algorithm effort.
- **Route simulator** lets you select a held-out invoice, change slotting and sequencing, choose A* or Dijkstra, introduce an aisle blockage, and replay the actual computed route.
- **Demand analytics** shows the real dataset’s quality funnel, catalogue and order frequencies.
- **Methodology** explains assumptions, coverage and uncertainty. CSV exports are provided for further work in Excel.

## Research question

Could a small/mid-sized retailer reduce simulated single-picker travel using demand-aware inventory placement and nearest-neighbour pick sequencing, compared with an explicit random-placement/input-order baseline?

### Reproduce from the original dataset

The full workbook is deliberately not duplicated in this repository. The prepared SQLite database is not tracked in GitHub; the data loader downloads and verifies the public source automatically. The precomputed dashboard can run without downloading the workbook or generating the database. To regenerate:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m warehouse.ingest
python -m warehouse.experiments
python -m unittest discover -s tests -v
python run.py --open
```

On Windows replace activation with `.venv\Scripts\activate` (or use the venv executable). The official download is about 44 MB; workbook parsing may take several minutes. Python 3.11+ is required for ingestion (SHA-256 streamed via hashlib.file_digest). The packaged dashboard works offline with no Python dependencies.

After ingestion, to reproduce the experiments only, run `python3 -m warehouse.experiments`; it uses the generated database. Timing results vary by machine. The deterministic storage and order-distance comparisons should match, given the same source release and seeds.

## Design

```text
UCI Online Retail II XLSX -> audit filters + transaction database (SQLite)
                                     |
                         chronological train/holdout split
                                     |
                 training demand frequencies -> storage assignments
                                     |
                paired warehouse simulations on held-out invoices
                                     |
                    SQLite + CSV results + browser dashboard
```

| File | Role |
|---|---|
| warehouse/ingest.py | Verified download, streaming ETL, rejects and aggregation |
| warehouse/routing.py | Independent A*/Dijkstra, BFS distance caching, slotting and sequence heuristics, dynamic route replay |
| warehouse/experiments.py | Chronological evaluation, four-policy comparison, random-seed robustness, benchmarks, day-block bootstrap and sensitivity |
| run.py | Local HTTP server, validation, simulator API |
| static/ | Responsive browser UI (HTML, CSS, JavaScript) |
| sql/analytics.sql | Five business queries including CTEs, window functions and paired comparison |
| data/warehouse.sqlite | Generated locally; filtered, aggregated source order data and simulated result records |
| results/ | Precomputed summary and CSVs; compressed order-level route measurements |
| tests/ | Algorithm validity, route safety in the grid model, data reconciliation and API validation |
| docs/ | Business case, data dictionary and assumptions |

## Data and attribution

Daqing Chen, *Online Retail II* (2012), UCI Machine Learning Repository, DOI [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D). [Source](https://archive.ics.uci.edu/dataset/502/online+retail+ii). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Data were filtered and aggregated; customer identifiers and prices are not retained. Use source attribution if redistributing results or the database.

This is a standalone personal portfolio project maintained under Maryam Ali's account, with substantial AI assistance in the implementation and documentation. Its experiments are reproducible, and all operational outcomes are modelled rather than measured in a deployed warehouse.

## Real-world context

Warehouse optimisation already exists commercially, e.g. [Locus Robotics](https://locusrobotics.com/platform/how-it-works/) and [Amazon Robotics](https://www.aboutamazon.com/news/operations/amazon-hercules-robot). This small-scale research prototype is not a replication of either product, nor an actual automation controller. It provides a transparent comparison of policies under explicit assumptions.
