import asyncio
import base64
import hashlib
import os

SSH_HOST = "127.0.0.1"
SSH_PORT = 22
LISTEN_PORT = int(os.environ.get("PORT", "8080"))
WS_PATH = os.environ.get("WS_PATH", "/ws")
WS_MAGIC = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


async def pipe(reader, writer):
    try:
        while True:
            data = await reader.read(8192)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    except Exception:
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


async def handle_client(client_reader, client_writer):
    try:
        buf = b""
        while b"\r\n\r\n" not in buf and len(buf) < 16384:
            chunk = await asyncio.wait_for(client_reader.read(4096), timeout=15)
            if not chunk:
                client_writer.close()
                return
            buf += chunk

        if b"\r\n\r\n" not in buf:
            client_writer.write(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n")
            await client_writer.drain()
            client_writer.close()
            return

        header_bytes, leftover = buf.split(b"\r\n\r\n", 1)
        lines = header_bytes.decode("latin-1", errors="ignore").split("\r\n")
        req_line = lines[0] if lines else ""
        parts = req_line.split(" ")
        path = parts[1] if len(parts) > 1 else "/"

        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()

        if "websocket" not in headers.get("upgrade", "").lower():
            client_writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 2\r\n\r\nOK"
            )
            await client_writer.drain()
            client_writer.close()
            return

        if WS_PATH and not path.startswith(WS_PATH):
            client_writer.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n")
            await client_writer.drain()
            client_writer.close()
            return

        resp_lines = [
            "HTTP/1.1 101 Switching Protocols",
            "Upgrade: websocket",
            "Connection: Upgrade",
        ]
        ws_key = headers.get("sec-websocket-key")
        if ws_key:
            accept = base64.b64encode(
                hashlib.sha1((ws_key + WS_MAGIC).encode("utf-8")).digest()
            ).decode("ascii")
            resp_lines.append(f"Sec-WebSocket-Accept: {accept}")

        client_writer.write(("\r\n".join(resp_lines) + "\r\n\r\n").encode("latin-1"))
        await client_writer.drain()

        ssh_reader, ssh_writer = await asyncio.open_connection(SSH_HOST, SSH_PORT)
        if leftover:
            ssh_writer.write(leftover)
            await ssh_writer.drain()

        await asyncio.gather(
            pipe(client_reader, ssh_writer),
            pipe(ssh_reader, client_writer),
        )
    except Exception:
        try:
            client_writer.close()
        except Exception:
            pass


async def main():
    server = await asyncio.start_server(handle_client, "0.0.0.0", LISTEN_PORT)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
