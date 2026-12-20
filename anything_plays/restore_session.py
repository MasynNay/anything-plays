"""Coordinate Tk lifecycle transitions with one offline save transaction."""
from functools import wraps
from threading import RLock


def _idle(app):
    """Probe plain Python state only. Never call a Tk variable from a worker."""
    try:
        emu = app.emu
        worker = emu.thread
        process = getattr(app, "external_process", None)
        return (not app._closing and not getattr(app, "_core_install_busy", False)
                and not getattr(app, "current_rom", None)
                and emu.running is False and emu.launching is False
                and (worker is None or worker.is_alive() is False)
                and (process is None or type(process.poll()) is int))
    except Exception:
        return False


class RestoreGate:
    """Each App owns one gate. Never hold the lock through Tk callbacks or I/O."""

    def __init__(self):
        self._lock = RLock()
        self._active = None
        self._transitions = 0
        self._retiring = []
        self._epoch = 0

    @property
    def active(self):
        with self._lock:
            return self._active is not None

    @property
    def epoch(self):
        with self._lock:
            return self._epoch

    def retiring(self, process):
        # The external launcher detaches the handle before shutdown. An
        # unconfirmed exit must still prevent new restore transactions.
        with self._lock:
            self._prune()
            if process is not None and not any(p is process for p in self._retiring):
                self._retiring.append(process)

    def _prune(self):
        for process in tuple(self._retiring):
            try:
                if type(process.poll()) is int:
                    self._retiring.remove(process)
            except Exception:
                pass

    def begin_transition(self):
        with self._lock:
            if self._active is not None:
                return False
            self._transitions += 1
            self._epoch += 1
            return True

    def end_transition(self):
        with self._lock:
            self._transitions -= 1

    def acquire(self, app, epoch):
        with self._lock:
            self._prune()
            if (self._active is not None or self._transitions or self._retiring
                    or epoch != self._epoch or not _idle(app)
                    or getattr(app, "_restore_gate", None) is not self):
                return None
            self._epoch += 1
            self._active = _Lease(self, app)
            return self._active


class _Lease:
    def __init__(self, gate, app):
        self._gate = gate
        self._app = app

    def ready(self):
        gate = self._gate
        with gate._lock:
            return (gate._active is self and not gate._retiring and
                    getattr(self._app, "_restore_gate", None) is gate and _idle(self._app))

    def release(self):
        with self._gate._lock:
            if self._gate._active is self:
                self._gate._active = None


def lifecycle_action(method):
    """Also reserve transitions across nested event loops in Tk dialogs."""
    @wraps(method)
    def wrapped(app, *args, **kwargs):
        gate = getattr(app, "_restore_gate", None)
        if not isinstance(gate, RestoreGate):
            return method(app, *args, **kwargs)
        if not gate.begin_transition():
            # Tk has already applied these selector values before dispatch.
            if method.__name__ == "switch_system":
                app.system_key.set(app._active_profile_system)
            elif method.__name__ == "_switch_3d_backend":
                system = args[0] if args else kwargs["system"]
                selection = app.n64_embedded if system == "n64" else app.gamecube_embedded
                selection.set(not selection.get() if app.external_fallback_enabled else True)
            app.game_status.set("Save restoration in progress. Retry when it finishes.")
            return False
        try:
            return method(app, *args, **kwargs)
        finally:
            gate.end_transition()
    return wrapped
