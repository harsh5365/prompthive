# Grafana provisioning

[Project status](../../../status.md) · [Requirements and acceptance checks](../../../docs/requirements/analytics/grafana.md)

[Compose](../../../compose.yaml) provisions [nine analytics dashboards](../../../infrastructure/grafana/dashboards/) and a separate server dashboard. Product metric coverage is tracked under [ANA-04](../analytics.md).

- [x] **GRA-01** The [smoke test](../../../tests/compose_smoke.py) loaded all nine dashboard definitions on fresh volumes and ran every panel query through Grafana, including the account selector.
- [x] **GRA-02** The [Grafana client](../../../infrastructure/keycloak/prompt-manager-realm.json) uses PKCE. Only application admins receive Viewer access. The smoke test verifies denial for a regular user.
- [x] **GRA-03** [Provisioning](../../../services/web/src/app/modules/analytics/provision.py) grants the reporting login access to eight approved views including live balances. The [permission test](../../../services/web/tests/test_reporting.py) verified denied writes and denied reads of events, audit logs, executions, keys, prompt versions and email records on fresh and existing volumes.
