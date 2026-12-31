# Admin analytics

[Project status](../../status.md) · [Requirements and acceptance checks](../../docs/requirements/analytics.md)

- [x] **ANA-01** The [Compose smoke test](../../tests/compose_smoke.py) verified Keycloak admin access and denied ordinary users direct API, dashboard and data source requests. The [Users dashboard](../../infrastructure/grafana/dashboards/users.json) filters usage by account UUID.
- [x] **ANA-02** [Reporting views](../../services/web/src/app/modules/analytics/migrations/versions/82ef7e8eba37_metadata_reporting_views.py) use the first version for creation and the executed version for runs. The [integration test](../../services/web/tests/test_execution.py) verified one Coding prompt for Alice and two simulated runs for Bob after a subsequent edit.
- [x] **ANA-03** The [execution tests](../../services/web/tests/test_execution.py) checked private input and output markers against admin reports and Explore. [Database permission tests](../../services/web/tests/test_reporting.py) verified the reporting login cannot read private history.
- [ ] **ANA-04** Build Overview, Users, Prompts, Execution, Financial, Search, Discovery, Email and AI processing dashboards. Test each through [Grafana provisioning](analytics/grafana.md).
- [ ] **ANA-05** Add an account selector and verify all ten PRD information groups, including read-only moderation history.
- [ ] **ANA-06** Correlate sign-in, search, click, bookmark, run and fork events. Inspect the resulting timeline for ordering and sensitive data.
- [ ] **ANA-07** Connect live and scheduled reporting to [metric targets](analytics/metrics.md). Measure delay from product action to visible dashboard update.

## Remaining coverage

All nine dashboards loaded and their queries ran on fresh Compose volumes. Search still needs event producers. Signups, retention, tags, forks, trending, embedding duration and categorization failures remain incomplete. The account selector covers revisions, runs, models, outcomes and settled credits. Account details, search behaviour and moderation history remain open.

Run and email reports currently follow operational history. Deleting a run removes it from those reports. Independent facts and longer retention remain under [events](analytics/events.md) and [metrics](analytics/metrics.md).
