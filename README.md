# PostgreSQL OptiScope — SQL Query Optimizer and Visualizer

> **Database Systems (DBMS) Course Project (CS301)**  
> **Department of Computer Science & Engineering, IIT Ropar**  
> **Faculty:** Prof. Manish Kumar  
> **Group Members:** Harsh Dalal, Dhaval Jain, Tanish Jain, Rhydam Sharma, Tanmay Gupta  
> **Date:** October 2026

---

## 1. Project Background and Objective

When SQL queries execute in PostgreSQL, the database engine's cost-based query optimizer selects an **execution plan** (a tree of physical operators such as Sequential Scan, Index Scan, Hash Join, Nested Loop, and Sort). Although multiple plans return identical result tuples, their execution latencies can diverge by orders of magnitude.

Recent database research—notably *Leis et al. (PVLDB 2025)* and *JOB-Complex (VLDB AIDB 2025)*—demonstrates that sub-optimal execution plans predominantly arise from **cardinality estimation errors** (inaccurate predictions of the number of rows intermediate operators will produce).

**PostgreSQL OptiScope** is an evidence-based query optimization and plan visualization platform built directly on top of PostgreSQL. PostgreSQL remains the database engine; OptiScope does not simulate or replace PostgreSQL, but rather:

1. Executes SQL queries against live PostgreSQL instances.
2. Extracts and parses hierarchical JSON execution plans with loop and inclusive/exclusive timing semantics.
3. Computes **Q-error** for every plan node under a mathematically rigorous, documented zero-row policy.
4. Diagnoses performance bottlenecks using an explainable, rule-based diagnostic engine.
5. Generates a bounded, documented set of alternative execution plans using transaction-local (`SET LOCAL`) planner settings.
6. Benchmarks valid candidate plans under controlled repeated conditions (calculating medians and spreads).
7. Verifies mathematical result equivalence (comparing row counts and SHA-256 hashes of sorted result tuples, accounting for NULLs and duplicates).
8. Evaluates **Speedup** and the **Empirical Candidate Gap**:
   $$\text{Speedup} = \frac{T_{\text{baseline}}}{T_{\text{candidate}}}$$
   $$\text{Empirical Candidate Gap} = \frac{T_{\text{baseline}}}{T_{\text{fastest valid candidate}}}$$
9. Applies a **Workload Regression Guard** across a benchmark suite to reject optimizations that degrade global system throughput.
10. Renders an interactive visualization interface built with React, Tailwind CSS, and React Flow.

---

## 2. System Architecture

```
CS301-Project/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI application entrypoint
│   │   ├── config.py                # Environment configuration settings
│   │   ├── database/
│   │   │   ├── connection.py        # Managed psycopg connection pool & SET LOCAL handler
│   │   │   └── schema.py            # PostgreSQL catalog schema & index introspection
│   │   ├── api/routes/
│   │   │   ├── database.py          # /api/database (status, tables, schema inspector)
│   │   │   ├── query.py             # /api/query (read-only execution, EXPLAIN ANALYZE)
│   │   │   ├── optimizer.py         # /api/optimizer (candidates, evaluate, recommend)
│   │   │   └── workload.py          # /api/workload (catalog, suite runner, export)
│   │   ├── services/
│   │   │   ├── query_validator.py   # AST-based read-only enforcement
│   │   │   ├── query_executor.py    # Baseline runner & sample row fetcher
│   │   │   ├── explain_parser.py    # Recursive plan parser & loop-adjusted timing
│   │   │   ├── cardinality_analyzer.py # Q-error calculation & zero-row policy
│   │   │   ├── diagnostic_engine.py # Rule-based heuristics with caveats
│   │   │   ├── candidate_generator.py # Transaction-scoped planner settings
│   │   │   ├── benchmark_engine.py  # Repeated runs, medians & spread
│   │   │   ├── equivalence_checker.py # SHA-256 result tuple verification
│   │   │   ├── regression_guard.py  # Workload suite regression detector
│   │   │   └── recommendation_engine.py # Evidence-based optimization recommender
│   │   └── workload/
│   │       ├── queries.py           # 10 representative benchmark queries
│   │       └── seed_db.py           # Realistic skewed/correlated dataset generator
│   ├── tests/
│   │   ├── test_query_validator.py  # Query safety & AST tests
│   │   ├── test_explain_parser.py   # Recursive parser & exclusive time tests
│   │   ├── test_cardinality_analyzer.py # Q-error & zero-row policy tests
│   │   ├── test_diagnostics.py      # Diagnostic rules & caveat tests
│   │   ├── test_equivalence_checker.py # Result equivalence & hash tests
│   │   ├── test_optimizer.py        # Candidate generation & recommendation tests
│   │   ├── test_api.py              # FastAPI endpoint tests
│   │   └── verify_e2e.py            # Live end-to-end integration verification
│   ├── sql/
│   │   └── 01_schema.sql            # Relational schema DDL & indexes
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/client.ts            # Typed API client
│   │   ├── components/
│   │   │   ├── Navbar.tsx           # Global header with live PostgreSQL status badge
│   │   │   ├── plan-tree/
│   │   │   │   ├── PlanVisualizer.tsx # Interactive hierarchical plan operator tree
│   │   │   │   └── NodeInspector.tsx  # Clickable operator inspection drawer
│   │   │   └── diagnostics/
│   │   │       └── DiagnosticsList.tsx # Expandable alerts with plan evidence & caveats
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx        # Overview, metrics, research context & quick launcher
│   │   │   ├── QueryAnalyzer.tsx    # SQL editor, plan visualizer, Q-error & diagnostics
│   │   │   ├── PlanComparison.tsx   # Side-by-side baseline vs candidate plan benchmark
│   │   │   ├── WorkloadBenchmark.tsx # 10-query benchmark suite runner & charts
│   │   │   ├── Recommendations.tsx  # Evidence-based recommendation & regression guard
│   │   │   └── SettingsDatabase.tsx # DB connection, table browser & parameters
│   │   ├── types/index.ts           # TypeScript interfaces
│   │   ├── App.tsx                  # Application shell & state coordination
│   │   └── main.tsx
│   ├── package.json
│   ├── vite.config.ts
│   └── tailwind.config.js
└── README.md
```

---

## 3. Cardinality Estimation & Q-Error Mathematics

Cardinality estimation error measures the discrepancy between what the optimizer estimated an operator would produce versus the empirical number of rows emitted at runtime:

$$Q\text{-error} = \max\left(\frac{E}{A}, \frac{A}{E}\right)$$

Where $E$ represents Estimated Rows (`Plan Rows`) and $A$ represents Actual Rows (`Actual Rows` per loop in `EXPLAIN ANALYZE`).

### Documented Zero-Row Handling Policy
In practical query analysis, operators or filter predicates may return 0 actual rows, or the optimizer may estimate 0 rows. To avoid undefined division by zero while preserving monotonicity, OptiScope applies the following documented policy:

| Case | Condition | Q-Error Definition | Cardinality Nature Tag |
| :--- | :--- | :--- | :--- |
| **Exact Match** | $E = A$ | $1.0$ | `exact` |
| **Both Zero** | $E = 0 \land A = 0$ | $1.0$ | `exact` |
| **Zero Actual** | $A = 0 \land E > 0$ | $\max(E, 1.0)$ | `zero_actual` |
| **Zero Estimated** | $E = 0 \land A > 0$ | $\max(A, 1.0)$ | `zero_estimated` |
| **Overestimated** | $E > A > 0$ | $\frac{E}{A}$ | `overestimated` |
| **Underestimated** | $A > E > 0$ | $\frac{A}{E}$ | `underestimated` |

In addition to arithmetic mean, OptiScope calculates the **Geometric Mean Q-error** across all evaluated nodes:

$$\text{Geometric Mean} = \exp\left(\frac{1}{N} \sum_{i=1}^N \ln(\max(1.0, Q_i))\right)$$

Because cardinality errors span multiple orders of magnitude, geometric mean provides a statistically unbiased central tendency metric.

---

## 4. Alternative Candidate Generation & Verification

Alternative candidates are produced by selectively toggling PostgreSQL planner cost parameters inside controlled, transaction-scoped blocks (`SET LOCAL`):

1. **Force Hash Join:** `enable_nestloop = off`, `enable_mergejoin = off`
2. **Force Nested Loop:** `enable_hashjoin = off`, `enable_mergejoin = off`
3. **Force Merge Join:** `enable_hashjoin = off`, `enable_nestloop = off`
4. **Prefer Index Paths:** `enable_seqscan = off`
5. **Prefer Sequential Paths:** `enable_indexscan = off`, `enable_indexonlyscan = off`, `enable_bitmapscan = off`
6. **Strict Join Order:** `join_collapse_limit = 1`, `from_collapse_limit = 1`
7. **Sort-Based Aggregation:** `enable_hashagg = off`

### Plan Verification Principle
Planner flags discourage rather than strictly dictate plans. For every candidate, OptiScope executes `EXPLAIN (FORMAT JSON)` and extracts a **structural plan signature**:

$$\text{Signature} = \text{NodeType}(\text{RelationName}, \text{IndexName}, [\text{ChildrenSignatures}])$$

- If a candidate's signature matches the baseline, it is cataloged as `Identical Plan` and excluded from benchmarking.
- Duplicate candidate plans are consolidated to avoid redundant execution.

---

## 5. Workload Regression Guard & Recommendation Policy

OptiScope never recommends an alternative plan based solely on lower optimizer cost. A candidate is recommended **only** if:

1. **Result Equivalence:** Sorted candidate output matches baseline output (SHA-256 checksum match, handling NULLs and duplicate rows).
2. **Measured Speedup:** Median execution time across $N \ge 3$ repetitions improves by at least $5\%$ ($\text{Speedup} \ge 1.05$).
3. **Workload Regression Guard:** The proposed planner configuration does not cause any query in the fixed workload suite to regress beyond the predefined threshold (default: $10\%$).

If a candidate achieves $2\times$ speedup on an isolated query but slows down a multi-table join query in the benchmark suite, the recommendation is **formally rejected** with clear regression evidence.

---

## 6. Setup and Installation Instructions

### Prerequisites
- **PostgreSQL 16+** (tested on PostgreSQL 18.2)
- **Python 3.10+** (tested on Python 3.12.6)
- **Node.js 18+** and **npm**

### Step 1: Database Setup
1. Ensure your PostgreSQL service is running on port 5432.
2. Create the database:
   ```bash
   psql -U postgres -h localhost -c "CREATE DATABASE query_optimizer_db;"
   ```

### Step 2: Backend Setup
1. Navigate to `backend/`:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   # Windows
   python -m venv venv
   .\venv\Scripts\activate

   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Configure environment credentials in `.env` (copied from `.env.example`):
   ```env
   POSTGRES_HOST=localhost
   POSTGRES_PORT=5432
   POSTGRES_DB=query_optimizer_db
   POSTGRES_USER=postgres
   POSTGRES_PASSWORD=admin
   QUERY_TIMEOUT_MS=15000
   BENCHMARK_REPETITIONS=3
   REGRESSION_THRESHOLD_PERCENT=10.0
   ```
5. Seed the benchmark schema and skewed dataset:
   ```bash
   python app/workload/seed_db.py
   ```
   *This populates 8 relational tables with ~40,000 tuples, builds indexes, and runs `ANALYZE`.*

### Step 3: Frontend Setup
1. Navigate to `frontend/`:
   ```bash
   cd ../frontend
   ```
2. Install Node dependencies:
   ```bash
   npm install
   ```
3. Build the frontend production bundle:
   ```bash
   npm run build
   ```

---

## 7. Running the Application

### Starting the Backend
From `backend/` with the virtual environment activated:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
API documentation (Swagger UI) is available at: `http://localhost:8000/docs`

### Starting the Frontend
From `frontend/`:
```bash
npm run dev
```
Open your browser at: `http://localhost:5173`

---

## 8. Running Automated Tests

OptiScope includes automated unit and integration tests covering the entire pipeline:

```bash
cd backend
.\venv\Scripts\pytest -c pytest.ini tests -v
```

### Running Live End-to-End Verification
To execute the live verification script against PostgreSQL:
```bash
python tests/verify_e2e.py
```
This runs baseline execution, Q-error computation, candidate generation, repeated benchmarking, and workload regression checks.

---

## 9. Representative Benchmark Workload

| ID | Name | Category | Join Depth & Features |
| :--- | :--- | :--- | :--- |
| **Q1** | Correlated Customer Spend | Correlated Filters | 2 tables; correlated predicates violating independence |
| **Q2** | Carrier Delivery Performance | Multi-Table Join | 4 tables (`orders`, `customers`, `shipments`, `order_items`) |
| **Q3** | Supplier Catalog Analytics | Non-Key Join | Non-key text join on `products.supplier_code = suppliers.supplier_code` |
| **Q4** | Defective Sentiment Review | Complex Text LIKE | Text pattern matching (`LIKE '%defective%'`) with sentiment skew |
| **Q5** | Shipping Delay Analysis | Column Comparison | Column-to-column comparison (`actual_days > estimated_days`) |
| **Q6** | Enterprise Sales Pipeline | 5-Table Join | Deep 5-table join across categories, products, orders, items, customers |
| **Q7** | Margin Calculation & Sorting | Sorting & Calcs | Explicit sort on computed gross margin expressions |
| **Q8** | High-Value Suspended Accounts | Selective Scan | Selective customer filter evaluating Seq Scan vs Index Scan |
| **Q9** | Skewed VIP Review Impact | Zipfian Skew | Skewed review distributions evaluating Hash Join behavior |
| **Q10** | End-to-End Fulfillment | 6-Table Join | Complete 6-table enterprise pipeline with multi-table constraints |

---

## 10. Research References

1. **V. Leis, A. Gubichev, A. Mirchev, P. Boncz, A. Kemper, T. Neumann.**  
   *"Still Asking: How Good Are Query Optimizers, Really?"*  
   Proceedings of the VLDB Endowment (PVLDB), 18(12), 2025, pp. 5531–5536. [DOI: 10.14778/3750601.3760521]
2. **Z. Li, O. Papaemmanouil, M. Cherniack.**  
   *"OptMark: A Toolkit for Benchmarking Query Optimizers."*  
   arXiv:1608.02611, 2016.
3. **J. Wehrstein, T. Eckmann, R. Heinrich, C. Binnig.**  
   *"JOB-Complex: A Challenging Benchmark for Traditional & Learned Query Optimization."*  
   VLDB 2025 Workshop on AI & Database Systems (AIDB).
