"""
SSE（サーバーから画面へ、進み具合を少しずつ流す仕組み）の共通部品

採点（jobs.py）と書類作成（documents.py）で使う。
"""
import asyncio
import json
from typing import AsyncIterator

from fastapi.responses import StreamingResponse

# 処理の途中で、この秒数ごとに「まだ動いています」の合図（SSE のコメント行）を送る。
# 何も流れない時間が長いと、途中の中継（Next.js の rewrite、AWS の ALB など）が接続を切るため
KEEPALIVE_SECONDS = 10

# 実行中の処理（採点・書類作成。画面との接続が切れても、最後まで終えて保存するために参照を持っておく）
_running: set[asyncio.Task] = set()


def sse_response(events: AsyncIterator[dict]) -> StreamingResponse:
    """イベントを SSE で流す。処理そのものは別のタスクで動かし、画面が離れても止めない"""
    queue: asyncio.Queue = asyncio.Queue()

    async def produce():
        try:
            async for ev in events:
                await queue.put(ev)
        finally:
            await queue.put(None)  # 終わりの印

    task = asyncio.create_task(produce())
    _running.add(task)
    task.add_done_callback(_running.discard)

    async def body():
        while True:
            try:
                ev = await asyncio.wait_for(queue.get(), timeout=KEEPALIVE_SECONDS)
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"  # 「:」で始まる行は、画面側では無視される
                continue
            if ev is None:
                return
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        body(), media_type="text/event-stream",
        # no-transform：途中の中継に圧縮させない（圧縮されると、たまるまで届かない）
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
