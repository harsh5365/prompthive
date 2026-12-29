# Email delivery

[Project status](../../status.md) · [Requirements and acceptance checks](../requirements/delivery.md)

- [x] **EML-01** The [editor and history](../../services/frontend/app/prompts/email-result.tsx) support a verified self address or another recipient. The [Compose check](../../tests/funded_smoke.py) captured four messages in local Mailpit. It checked both formats, recipient isolation and cancellation. Chrome verified that signing in opens the requested result and a mismatched account cannot read it.
- [x] **EML-02** The [delivery repository](../../services/web/src/app/modules/delivery/repositories/sql_delivery_repository.py) tracks attempts separately from execution. The [funded test](../../tests/funded_smoke.sh) injected a temporary SMTP rejection and verified one generation and one charge for the delivered run. [Integration tests](../../services/web/tests/test_execution.py) cover manual retries, duplicate tasks, uncertain outcomes, revocation and deletion.

[OPEN-03](../requirements/open-decisions.md) remains open for production. The current defaults use an explicit queue button, a private link, verified recipient sign-in and a limit of ten unique address and format pairs per run. Real SMTP delivery and paid provider calls were not tested.
