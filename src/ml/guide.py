"""Нейросеть-проводник поиска: по статистике данных предсказывает лучший конфиг
трансформации, чтобы не перебирать все 512–16 384 варианта.

Замер (docs/research/_exp_nn_guide.py): MLP по гистограмме байтов даёт top-1 47.9 %,
top-5 64.6 % против random 1.6/7.8 %. Точный поиск в π сеть НЕ заменяет (индекс и GPU
быстрее и точнее) — она только сужает список кандидатов (прунер).

Признаки: нормированная гистограмма байтов (256 float32).
Классы: фиксированный список конфигов (kind, prm) — см. DEFAULT_CFGS.
Хранение: data/ml/guide.pt (веса) + data/ml/guide_dataset.jsonl (примеры, дообучение).
torch импортируется опционально: без него Guide.predict возвращает None (полный скан).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

try:
    import torch
    import torch.nn as nn
except Exception:                                    # noqa: BLE001
    torch = None
    nn = None

ROOT = Path(__file__).resolve().parents[2]
ML_DIR = ROOT / "data" / "ml"
WEIGHTS = ML_DIR / "guide.pt"
DATASET = ML_DIR / "guide_dataset.jsonl"

# (kind, prm): 64 класса — xor/add × prm 0..63 (шаг 2) — как в замере
DEFAULT_CFGS = [(k, p) for k in ("xor", "add") for p in range(0, 64, 2)]


def features(data: bytes) -> np.ndarray:
    """Нормированная гистограмма байтов (256)."""
    h = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=256).astype(np.float32)
    s = h.sum()
    return h / s if s else h


def _model(n_out: int):
    return nn.Sequential(nn.Linear(256, 128), nn.ReLU(),
                         nn.Linear(128, 64), nn.ReLU(), nn.Linear(64, n_out))


class Guide:
    """Проводник: признаки → вероятности конфигов.

    weights=None → автоматически берём 128-классовую модель (const, kind, prm),
    если рядом лежат guide128.pt и guide128_cfgs.json; иначе — старую guide.pt.
    """

    def __init__(self, cfgs=None, weights=None):
        self.cfgs = None
        cand = []
        if cfgs is not None:
            cand = [(list(cfgs), WEIGHTS)]
        else:
            cand = [(None, ML_DIR / "guide192.pt"), (None, ML_DIR / "guide128.pt"),
                    (None, WEIGHTS)]
        for cf, wt in cand:
            try:
                if cf is None:
                    cj = ML_DIR / (Path(wt).stem + "_cfgs.json")
                    if cj.exists():
                        cf = [tuple(x) for x in json.loads(
                            cj.read_text(encoding="utf-8"))["cfgs"]]
                    else:
                        cf = list(DEFAULT_CFGS)
                if not Path(wt).exists() or torch is None:
                    continue
                m = _model(len(cf))
                m.load_state_dict(torch.load(wt, map_location="cpu"))
                m.eval()
                self.cfgs, self.model = list(cf), m
                return
            except Exception:                    # noqa: BLE001
                continue
        self.cfgs = list(cfgs or DEFAULT_CFGS)
        self.model = None

    # ---------------------------------------------------------------- обучение
    def train(self, samples, epochs: int = 60, lr: float = 3e-3, batch: int = 32):
        """samples: список (data: bytes, cfg_index: int). Возвращает точность на том же наборе."""
        if torch is None or not samples:
            return None
        X = torch.tensor(np.stack([features(d) for d, _i in samples]))
        y = torch.tensor([i for _d, i in samples])
        self.model = _model(len(self.cfgs))
        opt = torch.optim.Adam(self.model.parameters(), lr=lr)
        lossf = nn.CrossEntropyLoss()
        for _ in range(epochs):
            perm = torch.randperm(len(X))
            for s in range(0, len(X), batch):
                idx = perm[s:s + batch]
                opt.zero_grad()
                loss = lossf(self.model(X[idx]), y[idx])
                loss.backward()
                opt.step()
        self.model.eval()
        with torch.no_grad():
            acc = (self.model(X).argmax(1) == y).float().mean().item()
        return acc

    def save(self, path: Path = WEIGHTS):
        if self.model is None:
            return False
        ML_DIR.mkdir(parents=True, exist_ok=True)
        torch.save(self.model.state_dict(), path)
        return True

    # -------------------------------------------------------------- предсказание
    def predict(self, data: bytes, k: int = 8):
        """Список до k кандидатов (kind, prm), лучшие первыми. None — модели нет."""
        if self.model is None:
            return None
        with torch.no_grad():
            x = torch.tensor(features(data))[None, :]
            p = torch.softmax(self.model(x), dim=1)[0]
            k = min(k, len(self.cfgs))
            idxs = p.topk(k).indices.tolist()
        return [self.cfgs[i] for i in idxs]


# ---------------------------------------------------------------- датасет (дообучение)
def add_sample(data: bytes, kind: str, prm: int, cfgs=None):
    """Записать пример (признаки + лучший конфиг) для будущего дообучения.

    Конфиг сохраняется как есть (kind, prm) — даже если его нет в текущем наборе классов:
    датасет шире модели, при переучивании набор классов можно расширять.
    """
    cfgs = list(cfgs or DEFAULT_CFGS)
    ML_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATASET, "a", encoding="utf-8") as f:
        f.write(json.dumps({"hist": [round(float(x), 6) for x in features(data)],
                            "kind": kind, "prm": int(prm)}) + "\n")
    return True


def load_dataset(cfgs=None):
    """Прочитать датасет в формате JSONL → список (hist, cfg_index)."""
    cfgs = list(cfgs or DEFAULT_CFGS)
    out = []
    if not DATASET.exists():
        return out
    for line in DATASET.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
            out.append((np.array(r["hist"], dtype=np.float32),
                        cfgs.index((r["kind"], int(r["prm"])))))
        except Exception:                            # noqa: BLE001
            continue
    return out
