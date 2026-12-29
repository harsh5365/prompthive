from uuid import UUID, uuid4

from sqlalchemy import Engine, text

from app.modules.delivery.entities import Message

VISIBLE = "(p.public OR p.owner_id=r.actor)"
RUN = "JOIN execution.run r ON r.id=e.run_id JOIN prompts.prompt p ON p.id=r.prompt_id"


class SQLDeliveryRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def queue(self, actor: UUID, run: UUID, recipient: str, mode: str) -> UUID | None:
        params = dict(actor=actor, run=run, recipient=recipient, mode=mode, id=uuid4())
        with self.engine.begin() as db:
            if not db.scalar(text(f"""
                SELECT r.id FROM execution.run r JOIN prompts.prompt p ON p.id=r.prompt_id
                WHERE r.id=:run AND r.actor=:actor AND {VISIBLE}
                AND r.status IN ('queued','running','completed') AND NOT r.cancel_requested
                FOR UPDATE OF r
            """), params):
                return None
            existing = db.scalar(text("""
                SELECT id FROM delivery.email
                WHERE run_id=:run AND recipient=:recipient AND format=:mode
            """), params)
            if existing:
                return existing
            if db.scalar(text("SELECT count(*) FROM delivery.email WHERE run_id=:run"), params) >= 10:
                raise ValueError("Limit of 10 emails per run reached.")
            return db.scalar(text("""
                INSERT INTO delivery.email(id,run_id,recipient,format)
                VALUES (:id,:run,:recipient,:mode) RETURNING id
            """), params)

    def history(self, actor: UUID, run: UUID) -> list[dict]:
        with self.engine.connect() as db:
            rows = db.execute(text(f"""
                SELECT e.id,e.recipient,e.format,e.status,e.attempts
                FROM delivery.email e {RUN}
                WHERE r.actor=:actor AND r.id=:run AND {VISIBLE} ORDER BY e.created_at DESC
            """), dict(actor=actor, run=run))
            return [dict(row) for row in rows.mappings()]

    def result(self, key: UUID, recipient: str) -> str | None:
        with self.engine.connect() as db:
            return db.scalar(text(f"""
                SELECT r.output FROM delivery.email e {RUN}
                WHERE e.id=:key AND e.format='link' AND e.status='sent'
                AND e.recipient=:recipient AND r.status='completed' AND {VISIBLE}
            """), dict(key=key, recipient=recipient))

    def retry(self, actor: UUID, key: UUID) -> bool:
        with self.engine.begin() as db:
            return bool(db.scalar(text(f"""
                UPDATE delivery.email e SET status='queued',next_attempt=now(),updated_at=now()
                FROM execution.run r JOIN prompts.prompt p ON p.id=r.prompt_id
                WHERE e.id=:key AND r.id=e.run_id AND r.actor=:actor AND {VISIBLE}
                AND r.status='completed' AND e.status='failed' AND e.attempts<5
                RETURNING e.id
            """), dict(key=key, actor=actor)))

    def pending(self) -> list[UUID]:
        with self.engine.begin() as db:
            # An interrupted worker may already have handed the message to SMTP.
            db.execute(text("""
                UPDATE delivery.email SET status='unknown',updated_at=now()
                WHERE status='sending' AND updated_at<now()-interval '5 minutes'
            """))
            db.execute(text(f"""
                UPDATE delivery.email e SET status='cancelled',updated_at=now()
                FROM execution.run r JOIN prompts.prompt p ON p.id=r.prompt_id
                WHERE r.id=e.run_id AND e.status IN ('queued','retrying')
                AND (r.status IN ('failed','cancelled') OR NOT {VISIBLE})
            """))
            return list(db.scalars(text(f"""
                WITH due AS (
                    SELECT e.id FROM delivery.email e {RUN}
                    WHERE e.status IN ('queued','retrying') AND e.next_attempt<=now()
                    AND r.status='completed' AND {VISIBLE}
                    ORDER BY e.next_attempt LIMIT 50 FOR UPDATE OF e SKIP LOCKED
                )
                UPDATE delivery.email SET status='queued',next_attempt=now()+interval '1 minute'
                FROM due WHERE email.id=due.id RETURNING email.id
            """)))

    def claim(self, key: UUID) -> Message | None:
        with self.engine.begin() as db:
            row = db.execute(text(f"""
                UPDATE delivery.email e SET status='sending',updated_at=now(),attempts=attempts+1
                FROM execution.run r JOIN prompts.prompt p ON p.id=r.prompt_id
                WHERE e.id=:key AND r.id=e.run_id AND r.status='completed' AND {VISIBLE}
                AND e.status='queued'
                RETURNING e.id,e.recipient,e.format,r.output,e.attempts
            """), dict(key=key)).first()
            return Message(*row) if row else None

    def finish(self, key: UUID, status: str, delay: int) -> None:
        with self.engine.begin() as db:
            db.execute(text("""
                UPDATE delivery.email SET status=:status,updated_at=now(),
                    next_attempt=now()+make_interval(secs=>:delay)
                WHERE id=:key AND status='sending'
            """), dict(key=key, status=status, delay=delay))
