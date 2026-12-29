# Prometheus | Manufacturing decision tools

Evaluates constrained manufacturing applications against versioned tests and sandbox release gates.

**What happens when a supplier promises the same quantity three days later?** A planner still has 500 units allocated to a critical order. Only 150 will now arrive by the deadline. Prometheus lets the planner see the difference before deciding which delivery to expedite.

This local prototype explores a second question. Can teams build small operational tools cheaply enough to justify them, while still requiring evidence that each tool works? Prometheus pairs a restricted application language with versioned tests and 16 mandatory checks for sandbox release.

[Engineering walkthrough](ENGINEERING.md) · [Release checks](backend/gates.py) · [Browser scenarios](frontend/scripts/validate_candidate.mjs) · [Test suite](tests/)

## Two experiments you can reproduce

| Experiment | Change one input | What to look for |
|---|---|---|
| Supplier reconciliation | Move Apex commitment C-201 from Jan 31 to Feb 3, 2027 | R-101 needs 500 units by Feb 1. On-time supply falls from 400 to 150. Late supply rises from 100 to 350. R-102 stays covered. |
| Capacity planning | Reduce CNC planned downtime from 20 hours to zero | Demand stays at 100 hours. Net capacity rises from 80 to 100. Utilization falls from 125% to 100%, leaving zero spare hours. |

The supplier status stays **LATE**. A status-only dashboard would hide the extra 250 units at risk. The capacity example removes an overload on paper. A planner still needs to establish whether the downtime can safely move.

## Run locally

Use macOS with Python 3.11+, Node.js 22, npm, Make and Google Chrome. Setup downloads dependencies. Replay uses fictional inputs and requires no API key.

```sh
git clone https://github.com/sk-langoo/Agents.git
cd Agents/PROMETHEUS
make setup
make demo-prepare
make demo-preflight
make demo
```

Wait for both families to report PASS during preparation and preflight. Open [localhost:5173](http://localhost:5173), choose an approved run and follow **Factory Journey → Launch application**. Calculate once, edit the input above, calculate again and export the results as CSV. Ctrl-C stops the servers.

If Chrome fails to launch, run `make browser-check` and inspect `data/browser-check.log`. Set `PROMETHEUS_BROWSER_EXECUTABLE` to the absolute path of an installed compatible browser if necessary. After a renderer change, repeat preparation to collect fresh evidence.

## What AI does here

Replay loads predefined application definitions and test inputs. The local interpreter computes the results. Preparation runs the checks, including real browser interactions. Opening a completed run displays stored evidence and checks its validity.

The experimental live path can request structured model outputs, tests and calculated fields over approved base operations. The current [scope policy](backend/problem_review.py) only approves reviewed replay cases. **Live generation cannot earn normal sandbox authorization under this policy.** No live performance or cost claim is implied.

## Review the code

- Start with [the allocation logic](backend/runtime.py) and [capacity calculations](backend/operations.py). The same part can appear on multiple orders, so allocating supply twice would produce a misleading answer.
- Follow [workflow orchestration](backend/main.py) through [test review](backend/qa.py), [mutation checks](backend/mutation.py) and [certificate issuance](backend/release.py).
- Run `make verify` for the frontend build and complete Python suite including browser acceptance. For a shorter review, run `.venv/bin/python -m pytest -q tests/test_runtime.py tests/test_release_certificates.py`.

## Operating boundary

Keep the service on localhost with fictional data. The worker has resource limits but lacks full OS isolation. The local API lacks authentication and tenant separation. Sandbox approval covers the prototype only. The system makes no ERP updates, production scheduling decisions or machine-control changes. Business-case figures model potential capacity using illustrative assumptions.
