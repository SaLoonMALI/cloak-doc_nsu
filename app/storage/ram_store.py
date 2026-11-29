"""In-Memory Session Store (ТЗ 2.1.13.a, NFR-3). Никакой сериализации на диск."""
import atexit
import gc
from typing import Dict, Optional

from app.core.dto import SessionMapping


class RAMSessionStore:
    """
    Изолированный контейнер сессий в оперативной памяти.
    Сессия уничтожается по команде пользователя или при выходе из процесса.
    """

    def __init__(self, register_atexit: bool = True):
        self._sessions: Dict[str, SessionMapping] = {}
        self._current_id: Optional[str] = None
        if register_atexit:
            atexit.register(self.destroy_all)

    # --- жизненный цикл ---
    def create_session(self) -> SessionMapping:
        session = SessionMapping()
        self._sessions[session.session_id] = session
        self._current_id = session.session_id
        return session

    def get_session(self, session_id: str) -> Optional[SessionMapping]:
        return self._sessions.get(session_id)

    @property
    def current_session(self) -> Optional[SessionMapping]:
        if self._current_id is None:
            return None
        return self._sessions.get(self._current_id)

    def set_current(self, session_id: str) -> None:
        if session_id not in self._sessions:
            raise KeyError(f"Сессия {session_id} не найдена")
        self._current_id = session_id

    def destroy_session(self, session_id: str) -> None:
        """Затирание ссылок + принудительный GC (ТЗ 3.2.2)."""
        session = self._sessions.pop(session_id, None)
        if session is not None:
            session.clear()
            del session
        if self._current_id == session_id:
            self._current_id = None
        gc.collect()

    def destroy_all(self) -> None:
        for session in list(self._sessions.values()):
            session.clear()
        self._sessions.clear()
        self._current_id = None
        gc.collect()

    # --- метрики для UI ---
    @property
    def active_sessions_count(self) -> int:
        return len(self._sessions)
