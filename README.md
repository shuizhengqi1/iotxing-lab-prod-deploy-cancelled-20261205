# iotxing-lab-prod-deploy-cancelled-20261205

Fixture shop used in the 2026-12-05 iotxing.com essay
[prod-deploy-cancelled-mid-backfill](https://www.iotxing.com/prod-deploy-cancelled-mid-backfill/).

This is **not** a real merchant. Orders use addresses such as `chen@shop.invalid`.
There are no real card numbers and no real customer PII.

`lab-prod` is a stand-in "production" database (file-backed `prod/orders.json`
and `prod/deploy_state.json`). The GitHub Actions `deploy-production` job
updates that branch. `GITHUB_TOKEN` pushes to `lab-prod` do not start new
deploy runs; the workflow triggers only on `main`.

The live workflow on this repository is the **buggy** one:

```yaml
concurrency:
  group: production-deploy
  cancel-in-progress: true
```

That setting is reasonable for PR CI. It is not reasonable for a production
deploy that mutates a database mid-backfill. The recommended gate
(`cancel-in-progress: false` plus a migrating mutex) is shipped in the essay
kit, not installed as the required live workflow here, so the failure evidence
stays reproducible.

Fixture commits were written by hand, not by a live coding model.
