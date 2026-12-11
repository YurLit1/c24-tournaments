"""О6.3: a gateway connection gets close code 1012 when its gateway receives SIGTERM.

    docker compose exec -T app-b python - < web/tools/drain_check.py
    (meanwhile in another terminal: docker compose kill -s SIGTERM gateway-a)
"""

import asyncio
import os

import httpx
import websockets

API = "http://nginx:80"
ORIGIN = os.environ.get("CLIENT_ORIGIN", "http://localhost:8081")


async def main() -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        token = (await client.post(f"{API}/v1/auth/login", json={"login": "player3", "password": "player-pass"})).json()
        auth = {"Authorization": f"Bearer {token['access_token']}"}
        ticket = (await client.post(f"{API}/v1/ws-tickets", headers=auth)).json()["ticket"]
    async with websockets.connect(f"ws://gateway-a:8000/v1/ws?ticket={ticket}", origin=ORIGIN) as socket:
        print("connected", await socket.recv(), flush=True)
        try:
            while True:
                await asyncio.wait_for(socket.recv(), 60)
        except websockets.ConnectionClosed as closed:
            print("closed with", closed.rcvd.code if closed.rcvd else None, flush=True)


asyncio.run(main())
