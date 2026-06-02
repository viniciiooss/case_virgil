"""Headless end-to-end simulation — run the whole funnel and print a report.

    python -m scripts.simulate            # reset + run the full campaign
    python -m scripts.simulate --no-reset # run without wiping first

Useful for validating the agent without the UI (the Pareto team can run this).
"""
from __future__ import annotations

import argparse

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Event
from app.services import funnel
from app.sim import simulator as sim


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--event", default="vigil-summit-2026")
    parser.add_argument("--no-reset", action="store_true")
    args = parser.parse_args()

    session = SessionLocal()
    try:
        event = session.scalar(select(Event).where(Event.slug == args.event))
        if event is None:
            raise SystemExit(f"event '{args.event}' not found — run `python -m app.seed.seed` first")

        if not args.no_reset:
            sim.reset(session, event)

        print(f"\n=== Vigil Funnel Agent — simulating '{event.slug}' ===\n")
        for entry in sim.run_full(session, event):
            phase = entry["phase"]
            if phase == "capture":
                print(f"[capture]  registered {entry['registered']} leads (enriched + cadence planned)")
            elif phase == "event":
                print(f"[event]    attended={entry['attended']}  no_show={entry['no_show']}")
            else:
                d, r = entry["dispatch"], entry["reactions"]
                tag = f"{phase}/{entry['checkpoint']}"
                print(
                    f"[{tag:18}] sent={d['sent']:2} skip={d['skipped']:2} canc={d['cancelled']:2}"
                    f"  | confirm={r['confirmed']} decline={r['declined']} "
                    f"question={r['questions']} meeting={r['meetings_interest']}"
                )

        m = funnel.metrics(session, event)
        print("\n=== FUNNEL METRICS ===")
        print(f"  registered ......... {m['registered']}")
        print(f"  confirmed .......... {m['confirmed']}  ({m['confirmation_rate']*100:.0f}%)")
        print(f"  attended ........... {m['attended']}  ({m['attendance_rate']*100:.0f}% of registrants)")
        print(f"  attendance/confirmed {m['attendance_of_confirmed']*100:.0f}%  (anti-no-show goal: >70%)")
        print(f"  no-show ............ {m['no_show']}  ({m['no_show_rate']*100:.0f}%)")
        print(f"  meetings booked .... {m['meetings_scheduled']}  ({m['meeting_conversion']*100:.0f}% conversion)")
        print(f"  messages sent ...... {m['messages_sent']}")
        print()
    finally:
        from app import observability as obs

        obs.flush()
        session.close()


if __name__ == "__main__":
    main()
