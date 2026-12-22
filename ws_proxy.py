import asyncio
import os
import websockets

SSH_HOST = "127.0.0.1"
SSH_PORT = 22
LISTEN_PORT = int(os.environ.get("PORT", "8080"))
WS_PATH = os.environ.get("WS_PATH", "/ws")


async def pipe_ws_to_tcp(ws, writer):
    try:
        async for message in ws:
            data = message.encode() if isinstance(message, str) else message
            writer.write(data)
            await writer.drain()
    except Exception:
        pass
    finally:
        writer.close()


async def pipe_tcp_to_ws(reader, ws):
    try:
        while True:
            data = await reader.read(8192)
            if not data:
                break
            await ws.send(data)
    except Exception:
        pass
    finally:
        await ws.close()


async def handler(ws):
    path = getattr(getattr(ws, "request", None), "path", None) or getattr(ws, "path", "")
    if not path.startswith(WS_PATH):
        await ws.close(code=1008, reason="Invalid path")
        return

    reader, writer = await asyncio.open_connection(SSH_HOST, SSH_PORT)
    await asyncio.gather(
        pipe_ws_to_tcp(ws, writer),
        pipe_tcp_to_ws(reader, ws),
    )


async def main():
    async with websockets.serve(handler, "0.0.0.0", LISTEN_PORT, max_size=None):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
