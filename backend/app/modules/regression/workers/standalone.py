"""独立回归 Worker 进程入口（Phase 4 生产强化）。

部署时可拆为独立进程运行；若运行独立 Worker，请将应用侧
``REGRESSION_WORKER_ENABLED`` 设为 false，避免双 Worker 重复认领。

用法：:

    python -m app.modules.regression.workers.standalone
"""
from __future__ import annotations

import asyncio
import logging


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-5s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    from .regression_worker import worker_loop

    asyncio.run(worker_loop())


if __name__ == "__main__":
    main()
