"""Single-process transaction simulator, ring buffer stream, and 60s failure-spike check (§6.4.7, D-21)."""

from __future__ import annotations

import random
import threading
import time
from collections import deque
from datetime import timedelta
from typing import Any

from pymongo.database import Database

from app.config import get_settings
from app.data_gen.profiles import DEVICE_TYPES, MERCHANTS, METHOD_TO_PROVIDERS, METHODS, STATE_CITIES, STATE_CODES, STATES
from app.database.mongodb import get_db
from app.schemas.enums import DataSource, NotificationCategory, Role, Severity, TransactionStatus
from app.services.audit_service import log_audit
from app.services.notification_service import evaluate_failure_spike, notify
from app.utils.errors import ValidationAppError
from app.utils.ids import next_id
from app.utils.serialization import serialize_doc
from app.utils.timeutils import to_iso_z, utc_now


class SimulatorManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._seq: int = 0
        self._buffer: deque[dict[str, Any]] = deque(maxlen=500)
        self._pending_queue: list[tuple[float, str]] = []
        self._state: dict[str, Any] = {
            "running": False,
            "speed": 1,
            "started_at": None,
            "last_event_at": None,
            "events_generated": 0,
            "cap_reached": False,
            "last_error": None,
        }
        self._last_spike_check = 0.0
        self._rng = random.Random(2026)

    def get_state(self) -> dict[str, Any]:
        settings = get_settings()
        with self._lock:
            return {
                **self._state,
                "started_at": to_iso_z(self._state["started_at"]),
                "last_event_at": to_iso_z(self._state["last_event_at"]),
                "max_docs": settings.SIMULATOR_MAX_DOCS,
                "base_rate_per_min": settings.SIMULATOR_BASE_RATE_PER_MIN,
                "last_seq": self._seq,
            }

    def start_background_thread(self) -> None:
        settings = get_settings()
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            if settings.SIMULATOR_AUTOSTART:
                self._state["running"] = True
                self._state["started_at"] = utc_now()
            self._thread = threading.Thread(target=self._run_loop, name="payguard-simulator", daemon=True)
            self._thread.start()

    def stop_background_thread(self) -> None:
        self._stop_event.set()
        with self._lock:
            self._state["running"] = False

    def pause(self, db: Database, *, actor: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._lock:
            was_running = self._state["running"]
            self._state["running"] = False
        if was_running:
            log_audit(db, actor=actor, action="monitoring.paused", entity_type="monitoring", entity_id="simulator")
            try:
                notify(
                    db,
                    category=NotificationCategory.MONITORING.value,
                    severity=Severity.INFO.value,
                    title="Transaction simulator paused",
                    message="Live simulated transaction stream was paused.",
                    entity_type="monitoring",
                    entity_id="simulator",
                    deep_link="/monitoring",
                    dedupe_key=f"sim_pause:{int(utc_now().timestamp() // 10)}",
                    roles=[Role.ADMIN.value, Role.FRAUD_ANALYST.value],
                )
            except Exception:
                pass
        return self.get_state()

    def resume(self, db: Database, *, actor: dict[str, Any] | None = None) -> dict[str, Any]:
        settings = get_settings()
        sim_count = db["transactions"].count_documents({"data_source": DataSource.SIMULATOR.value})
        if sim_count >= settings.SIMULATOR_MAX_DOCS:
            with self._lock:
                self._state["running"] = False
                self._state["cap_reached"] = True
            return self.get_state()
        with self._lock:
            was_running = self._state["running"]
            self._state["running"] = True
            self._state["cap_reached"] = False
            if self._state["started_at"] is None:
                self._state["started_at"] = utc_now()
        if not was_running:
            log_audit(db, actor=actor, action="monitoring.resumed", entity_type="monitoring", entity_id="simulator")
        return self.get_state()

    def set_speed(self, db: Database, *, multiplier: int, actor: dict[str, Any] | None = None) -> dict[str, Any]:
        if multiplier not in (1, 2):
            raise ValidationAppError("Speed multiplier must be 1 or 2.", [{"field": "multiplier", "message": "Allowed: 1, 2"}])
        with self._lock:
            prev = self._state["speed"]
            self._state["speed"] = multiplier
        if prev != multiplier:
            log_audit(
                db,
                actor=actor,
                action="monitoring.speed_changed",
                entity_type="monitoring",
                entity_id="simulator",
                before_summary={"speed": prev},
                after_summary={"speed": multiplier},
            )
        return self.get_state()

    def _push_event(self, event_type: str, row_doc: dict[str, Any]) -> None:
        serialized = serialize_doc(row_doc)
        with self._lock:
            self._seq += 1
            self._buffer.append(
                {
                    "seq": self._seq,
                    "event_type": event_type,
                    "data_source": "simulator",
                    "transaction": serialized,
                    "emitted_at": to_iso_z(utc_now()),
                }
            )

    def generate_tick(self, db: Database, count: int = 1) -> int:
        """Generate `count` simulated transactions and resolve mature PENDING items (also testable directly)."""
        settings = get_settings()
        sim_count = db["transactions"].count_documents({"data_source": DataSource.SIMULATOR.value})
        if sim_count >= settings.SIMULATOR_MAX_DOCS:
            with self._lock:
                self._state["running"] = False
                self._state["cap_reached"] = True
            log_audit(db, actor=None, action="monitoring.cap_reached", entity_type="monitoring", entity_id="simulator")
            try:
                notify(
                    db,
                    category=NotificationCategory.MONITORING.value,
                    severity=Severity.HIGH.value,
                    title="Simulator document cap reached",
                    message=f"Simulated stream auto-paused at {settings.SIMULATOR_MAX_DOCS:,} documents.",
                    entity_type="monitoring",
                    entity_id="simulator",
                    deep_link="/monitoring",
                    dedupe_key=f"sim_cap:{sim_count}",
                    roles=[Role.ADMIN.value, Role.FRAUD_ANALYST.value],
                )
            except Exception:
                pass
            return 0

        emitted = 0
        now = utc_now()
        for _ in range(count):
            txn_id = next_id(db, "TXN")
            cust_num = self._rng.randint(1, 500)
            merchant = self._rng.choice(MERCHANTS)
            method = self._rng.choice(METHODS)
            provider = self._rng.choice(METHOD_TO_PROVIDERS[method])
            state = self._rng.choice(STATES)
            city = self._rng.choice(STATE_CITIES[state])
            dev_type = self._rng.choices(DEVICE_TYPES, weights=[62, 22, 16], k=1)[0]
            dev_id = f"DEV-{self._rng.getrandbits(16):04X}-{STATE_CODES[state]}"
            amt = round(min(500000.0, max(50.0, self._rng.lognormvariate(7.5, 0.9))), 2)

            doc = {
                "transaction_id": txn_id,
                "customer_id": f"CUST-{cust_num:04d}",
                "merchant_id": str(merchant["merchant_id"]),
                "merchant_name": str(merchant["merchant_name"]),
                "merchant_category": str(merchant["category"]),
                "device_id": dev_id,
                "device_type": dev_type,
                "transaction_amount": amt,
                "currency": "INR",
                "transaction_time": now,
                "payment_method": method,
                "provider_name": provider,
                "transaction_status": TransactionStatus.PENDING.value,
                "failure_reason": None,
                "latency_ms": self._rng.randint(80, 950),
                "transaction_location": {"state": state, "city": city},
                "account_age_days": self._rng.randint(15, 1200),
                "previous_transaction_count": self._rng.randint(0, 120),
                "is_fraud": None,
                "label_source": None,
                "latest_prediction": None,
                "data_source": DataSource.SIMULATOR.value,
                "created_at": now,
                "updated_at": now,
            }
            db["transactions"].insert_one(doc)
            self._push_event("created", doc)
            with self._lock:
                self._pending_queue.append((time.monotonic() + self._rng.uniform(1.0, 2.5), txn_id))
                self._state["events_generated"] += 1
                self._state["last_event_at"] = now
            emitted += 1
        return emitted

    def resolve_pending(self, db: Database, *, force_all: bool = False) -> int:
        now_mono = time.monotonic()
        due: list[str] = []
        with self._lock:
            still_pending = []
            for due_at, txn_id in self._pending_queue:
                if force_all or due_at <= now_mono:
                    due.append(txn_id)
                else:
                    still_pending.append((due_at, txn_id))
            self._pending_queue = still_pending

        resolved = 0
        for txn_id in due:
            txn_doc = db["transactions"].find_one({"transaction_id": txn_id})
            if not txn_doc:
                continue
            is_fail = self._rng.random() < 0.06
            new_status = TransactionStatus.FAILED.value if is_fail else TransactionStatus.SUCCESS.value
            reason = (
                self._rng.choice(["NETWORK_ERROR", "TIMEOUT", "INSUFFICIENT_FUNDS", "BANK_SERVER_ERROR"])
                if is_fail
                else None
            )
            now = utc_now()
            db["transactions"].update_one(
                {"transaction_id": txn_id},
                {"$set": {"transaction_status": new_status, "failure_reason": reason, "updated_at": now}},
            )
            try:
                from app.services.fraud_service import score_transaction_by_id

                score_transaction_by_id(db, txn_id, create_alert=True, eval_split="live")
            except Exception:
                pass
            updated = db["transactions"].find_one({"transaction_id": txn_id})
            if updated:
                self._push_event("updated", updated)
            resolved += 1
        return resolved

    def get_stream(self, *, after_seq: int = 0, limit: int = 100) -> dict[str, Any]:
        with self._lock:
            last_seq = self._seq
            reset = after_seq > last_seq
            if reset:
                events = list(self._buffer)[-limit:]
            else:
                events = [ev for ev in self._buffer if ev["seq"] > after_seq][:limit]
        return {
            "mode": "SIMULATED",
            "events": events,
            "last_seq": last_seq,
            "reset": reset,
            "server_time": to_iso_z(utc_now()),
            "state": self.get_state(),
        }

    def _run_loop(self) -> None:
        settings = get_settings()
        while not self._stop_event.is_set():
            try:
                db = get_db()
                now_mono = time.monotonic()
                if now_mono - self._last_spike_check >= 60.0:
                    self._last_spike_check = now_mono
                    try:
                        evaluate_failure_spike(db)
                    except Exception:
                        pass

                with self._lock:
                    running = self._state["running"]
                    speed = self._state["speed"]

                if running:
                    rate_per_sec = (settings.SIMULATOR_BASE_RATE_PER_MIN * speed) / 60.0
                    # Simple deterministic-friendly Poisson/Bernoulli tick every 1s
                    count = int(rate_per_sec) + (1 if self._rng.random() < (rate_per_sec % 1.0) else 0)
                    if count > 0:
                        self.generate_tick(db, count=count)
                self.resolve_pending(db, force_all=False)
                with self._lock:
                    self._state["last_error"] = None
            except Exception as exc:
                with self._lock:
                    self._state["last_error"] = type(exc).__name__
            self._stop_event.wait(1.0)


simulator_manager = SimulatorManager()
