Stand-in production state for the 2026-12-05 iotxing lab.

This branch is not a real merchant database. The deploy-production job
on main updates prod/orders.json and prod/deploy_state.json here.
Pushes to this branch do not trigger deploy.yml (that workflow only
runs on main, and GITHUB_TOKEN pushes do not start new workflow runs).
