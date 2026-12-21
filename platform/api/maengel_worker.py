"""Independent Mängelmelder timer and crawler; the API only queues and reads DB data."""
from __future__ import annotations

import logging
import os
import time

from psycopg.types.json import Jsonb

from app import REFRESH_SOURCE, db
from fetch_maengelmelder import refresh


logger = logging.getLogger(__name__)
POLL_SECONDS = 5


def auto_refresh_config() -> tuple[bool, int]:
    enabled = os.environ.get("MAENGELMELDER_AUTO_REFRESH_ENABLED", "0")
    if enabled not in {"0", "1"}:
        raise ValueError("MAENGELMELDER_AUTO_REFRESH_ENABLED muss 0 oder 1 sein")
    raw_minutes = os.environ.get("MAENGELMELDER_AUTO_REFRESH_MINUTES", "10")
    try:
        minutes = int(raw_minutes)
    except ValueError as error:
        raise ValueError("MAENGELMELDER_AUTO_REFRESH_MINUTES muss eine ganze Zahl sein") from error
    if not 10 <= minutes <= 1440:
        raise ValueError("MAENGELMELDER_AUTO_REFRESH_MINUTES muss zwischen 10 und 1440 liegen")
    return enabled == "1" and os.environ.get("MAENGELMELDER_WEB_CRAWL_ENABLED") == "1", minutes


def initialize_worker() -> None:
    enabled, minutes = auto_refresh_config()
    with db() as connection:
        with connection.transaction():
            connection.execute(
                """UPDATE source_refresh_runs SET state='failed',finished_at=now(),
                   message='Abgleich durch Worker-Neustart unterbrochen'
                   WHERE source_id=%s AND state='running'""", (REFRESH_SOURCE,),
            )
            connection.execute(
                """UPDATE source_refresh_schedule SET enabled=%s,interval_minutes=%s,
                   next_run_at=CASE WHEN NOT %s THEN NULL
                     WHEN enabled AND interval_minutes=%s AND next_run_at IS NOT NULL THEN next_run_at
                     ELSE now()+make_interval(mins => %s) END,
                   updated_at=now(),updated_by='environment' WHERE source_id=%s""",
                (enabled, minutes, enabled, minutes, minutes, REFRESH_SOURCE),
            )


def claim_scheduled_refresh() -> bool:
    """Queue one due run unless a manual or earlier scheduled job is pending."""
    if os.environ.get("MAENGELMELDER_WEB_CRAWL_ENABLED") != "1":
        return False
    with db() as connection:
        with connection.transaction():
            schedule = connection.execute(
                """SELECT enabled FROM source_refresh_schedule
                   WHERE source_id=%s AND enabled AND next_run_at<=now() FOR UPDATE""",
                (REFRESH_SOURCE,),
            ).fetchone()
            if not schedule:
                return False
            started = connection.execute(
                """INSERT INTO source_refresh_runs(source_id,state,requested_by)
                   VALUES (%s,'queued','system')
                   ON CONFLICT(source_id) DO UPDATE SET state='queued',requested_by='system',
                     requested_at=now(),finished_at=NULL,summary=NULL,message=''
                   WHERE source_refresh_runs.state NOT IN ('queued','running')
                   RETURNING source_id""", (REFRESH_SOURCE,),
            ).fetchone()
            if not started:
                return False
            connection.execute(
                """UPDATE source_refresh_schedule SET next_run_at=now()+make_interval(mins => interval_minutes)
                   WHERE source_id=%s""", (REFRESH_SOURCE,),
            )
            return True


def run_queued_refresh() -> bool:
    """Claim and complete one queued request; no web request runs in the API process."""
    with db() as connection:
        claimed = connection.execute(
            """UPDATE source_refresh_runs SET state='running' WHERE source_id=%s AND state='queued'
               RETURNING source_id""", (REFRESH_SOURCE,),
        ).fetchone()
    if not claimed:
        return False
    last_progress: dict[str, int] | None = None

    def report_progress(pages: int, reports: int, total: int) -> None:
        nonlocal last_progress
        last_progress = {"abgerufene_seiten": pages, "gepruefte_meldungen": reports, "portal_gesamtzahl": total}
        with db() as connection:
            connection.execute(
                """UPDATE source_refresh_runs SET summary=%s
                   WHERE source_id=%s AND state='running'""",
                (Jsonb(last_progress), REFRESH_SOURCE),
            )

    try:
        summary = refresh(progress=report_progress)
    except PermissionError as error:
        state, message, summary = "blocked", str(error)[:300], last_progress
    except (ValueError, TimeoutError) as error:
        state, message, summary = "failed", str(error)[:300], last_progress
    except Exception as error:
        state, message, summary = "failed", f"Abruf fehlgeschlagen ({type(error).__name__})", last_progress
        logger.warning("Mängelmelder-Abgleich fehlgeschlagen (%s)", type(error).__name__)
    else:
        state, message = "succeeded", "Abgleich abgeschlossen"
    with db() as connection:
        with connection.transaction():
            connection.execute(
                """UPDATE source_refresh_runs SET state=%s,finished_at=now(),message=%s,summary=%s
                   WHERE source_id=%s AND state='running'""",
                (state, message, Jsonb(summary) if summary is not None else None, REFRESH_SOURCE),
            )
            connection.execute(
                """UPDATE source_refresh_schedule
                   SET next_run_at=now()+make_interval(mins => interval_minutes)
                   WHERE source_id=%s AND enabled""", (REFRESH_SOURCE,),
            )
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    initialize_worker()
    while True:
        try:
            claim_scheduled_refresh()
            run_queued_refresh()
        except Exception as error:
            logger.warning("Mängelmelder-Worker: Lauf fehlgeschlagen (%s)", type(error).__name__)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
