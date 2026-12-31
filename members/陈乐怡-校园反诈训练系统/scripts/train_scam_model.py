# -*- coding: utf-8 -*-
"""训练本地反诈话术分类模型（TF-IDF 字符 n-gram + ComplementNB）。

运行方式：
    python scripts/train_scam_model.py
输出：
    models/scam_model.json  （词表、IDF、权重与验证集指标）
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from services.scam_model_trainer import main  # noqa: E402

if __name__ == "__main__":
    main()
