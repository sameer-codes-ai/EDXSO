# Assignment checkpoints

The work follows the five checkpoints on page 5 of the assignment. The commits group related changes for review. The suggested hour ranges describe the brief's phases.

| Phase | Suggested window | Checkpoint |
| --- | --- | --- |
| 1 | Hours 0–8 | Inventory the starter app, map the planned boundaries, and prepare a reproducible test environment |
| 2 | Hours 8–24 | Run asynchronous generation with a Redis queue, PostgreSQL reservations, and baseline metrics |
| 3 | Hours 24–48 | Add the frontend and edge protections, restrict the database role, and automate security checks |
| 4 | Hours 48–64 | Run integration, load, security, and alert checks and capture evidence |
| 5 | Hours 64–72 | Package the architecture diagrams, incident postmortem, runbooks, and final report |

## Starting point

The starter app exposed basic FastAPI health and home endpoints with PostgreSQL and Redis in Compose. It needed authenticated job submission and status, background workers, durable credit accounting, and a browser-facing edge. The browser is an untrusted client. The API validates identity and owns admission, PostgreSQL stores job and credit state, Redis transports job IDs, and the worker performs simulated generation. Credentials and generation implementation belong on the service side of the boundary. Synthetic accounts and credits are used throughout.

Runtime packages are fixed in `requirements.txt` and `constraints.txt`. The container images are fixed by digest as each service enters the stack. CI actions use full commit SHAs. When a pin changes, rebuild the affected image and repeat the relevant test and scan gates before promotion.
