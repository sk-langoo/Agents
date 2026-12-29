# Engineering walkthrough

## Trace a supplier decision

A planner needs 500 units on February 1 and 300 more on February 18. The [sample records](backend/browser_validation.py) supply exactly 800 units. Total supply alone cannot answer whether either order is covered on time.

| Commitment | Units | Original arrival | After edit |
|---|---:|---|---|
| C-201 | 250 | Jan 31 | Feb 3 |
| C-202 | 150 | Jan 31 | Jan 31 |
| C-204 | 100 | Feb 2 | Feb 2 |
| C-203 | 300 | Feb 5 | Feb 5 |

The [interpreter](backend/runtime.py) separates parts and plants, excludes cancelled commitments and reserves supply in requirement order. It consumes each allocated unit once. Initially C-201 and C-202 cover 400 units on time. C-204 supplies the last 100 late. Moving C-201 past the deadline leaves only C-202 on time. C-203 still covers the later requirement. The calculation omits inventory buffers, yields and downstream production dependencies.

## Follow a release decision

```mermaid
flowchart TD
  A[Business problem] --> B[Review scope and requirements]
  B --> C[Freeze tests]
  C --> D[Version application definition]
  D --> E[Run suite and domain baselines]
  E --> F[Collect security, worker and browser evidence]
  F --> G{All 16 gates pass?}
  G -->|No| H[Withhold authorization]
  G -->|Yes| I[Store internal certificate]
  I --> J{Evidence still current?}
  J -->|No| H
  J -->|Yes| K[Allow sample and execution requests]
```

1. **Scope.** The [review catalog](backend/problem_review.py) binds specific prompts to requirements. Classification alone cannot establish that a tool addresses the submitted problem.
2. **Evaluation.** The workflow freezes the test suite before engineering. [Version records](backend/versions.py) associate the definition with tests, reports and baseline evidence. The repair loop permits at most two attempts. [Mutation testing](backend/mutation.py) asks whether the assertions catch selected reference defects.
3. **Interaction.** A temporary loopback server exposes a single candidate to [Playwright](frontend/scripts/validate_candidate.mjs). The browser edits an input, checks that old results disappear, recalculates and inspects the downloaded CSV. It also exercises invalid inputs. A missing browser prevents approval.
4. **Authorization.** [Gate evaluation](backend/gates.py) requires every check. The [certificate](backend/release.py) binds the version and evidence to the renderer and runtime. The sample and execute handlers in [main.py](backend/main.py) recompute validity and return HTTP 403 when authorization is missing or stale. A historical dashboard count alone cannot establish current authorization.

## Design trade-offs

A restricted interpreter makes the supported operations inspectable. Adding a completely new decision family still requires engineering work. A shared renderer makes consistent interaction testing possible, but a renderer change can invalidate earlier approvals. Local SQLite keeps the demo portable. Its append-only certificate triggers and payload hashes provide internal consistency checks without external attestation.

## How to evaluate the hypothesis

Compare the same planner task against the existing process. Measure missed exceptions, incorrect escalations, task time and support effort. Include setup, data preparation and review in the cost. The default model assumes six hours per week over 50 weeks at 80% coverage. That yields 240 hours of potential capacity, worth $18,000 at an assumed $75 per hour. Realized savings require separate evidence.

For a negative test, inspect [missing certificate handling](tests/test_release_certificates.py) and the missing-browser cases in [integration tests](tests/test_integration.py). For the positive path, [acceptance tests](tests/acceptance/) require a working browser and actual sandbox authorization. Tests use temporary databases.
