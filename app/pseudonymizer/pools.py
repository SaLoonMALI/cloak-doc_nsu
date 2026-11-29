"""Пулы псевдонимов (ТЗ 4.3 PSEUDONYM_POOLS) с детерминированной выдачей."""
import json
from pathlib import Path
from typing import Dict, List, Optional

from app import settings
from app.core.dto import CategoryEnum


# Резервные пулы (используются, если JSON отсутствует).
# ВАЖНО: Строки не должны совпадать с тестовыми образцами!
DEFAULT_POOLS: Dict[str, List[str]] = {
    CategoryEnum.FIO.value: [
        "Александров А.А.", "Борисов Б.Б.", "Викторов В.В.",
        "Григорьев Г.Г.", "Дмитриев Д.Д.", "Егоров Е.Е.",
        "Жуков Ж.Ж.", "Зайцев З.З.", "Ильин И.И.",
        "Коновалов К.К.", "Лебедев Л.Л.", "Михайлов М.М.",
    ],
    CategoryEnum.ORG.value: [
        'ООО "Горизонт"', 'ЗАО "Стандарт"', 'ИП Петров',
        'ООО "Прогресс"', 'АО "ТехноСфера"', 'ООО "Будущее"',
    ],
    CategoryEnum.ADDRESS.value: [
        "г. Новосибирск, ул. Кирова, д. 15",
        "г. Екатеринбург, пр. Мира, д. 42",
        "г. Казань, ул. Баумана, д. 100",
        "г. Нижний Новгород, ул. Большая Покровская, д. 5",
    ],
    CategoryEnum.PHONE.value: [
        "+7 (900) 000-00-01", "+7 (900) 000-00-02",
        "+7 (900) 000-00-03", "+7 (900) 000-00-04",
    ],
    CategoryEnum.EMAIL.value: [
        "user1@example.com", "user2@example.com",
        "user3@example.com", "user4@example.com",
    ],
    CategoryEnum.CARD.value: [
        "4111 1111 1111 0001", "4111 1111 1111 0002",
        "5500 0000 0000 0001", "5500 0000 0000 0002",
    ],
}


class PseudonymPool:
    """
    Менеджер пулов. Выдача по индексу (НЕ random) — это гарантирует
    детерминированность и отсутствие коллизий внутри сессии.
    """

    def __init__(self, resources_dir: Optional[Path] = None):
        self._pools: Dict[str, List[str]] = {
            k: list(v) for k, v in DEFAULT_POOLS.items()
        }
        # Перекрываем значениями из settings.py (ТЗ 4.3)
        for cat, values in getattr(settings, "PSEUDONYM_POOLS", {}).items():
            if values:
                self._pools[cat] = list(dict.fromkeys(values))

        if resources_dir is None:
            resources_dir = Path(__file__).resolve().parents[2] / "resources"
        self._load_from_json(Path(resources_dir))

    def _load_from_json(self, resources_dir: Path) -> None:
        """resources/pools/fio_pool.json -> категория FIO."""
        pools_dir = resources_dir / "pools"
        if not pools_dir.is_dir():
            return
        for json_file in sorted(pools_dir.glob("*.json")):
            category = json_file.stem.upper().replace("_POOL", "")
            try:
                data = json.loads(json_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                print(f"[PseudonymPool] Пропуск {json_file.name}: {exc}")
                continue
            if isinstance(data, list) and all(isinstance(x, str) for x in data) and data:
                self._pools[category] = list(dict.fromkeys(data))

    def categories(self) -> List[str]:
        return sorted(self._pools)

    def get(self, category: str, index: int) -> Optional[str]:
        """
        Возвращает псевдоним по индексу.
        При исчерпании пула добавляет числовой суффикс — уникальность сохраняется.
        """
        pool = self._pools.get(category)
        if not pool:
            return None
        if index < len(pool):
            return pool[index]
        base = pool[index % len(pool)]
        cycle = index // len(pool) + 1
        return f"{base} №{cycle}"
