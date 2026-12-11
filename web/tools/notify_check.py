"""О4.1–О5.2: payment through the long operation, notification on two gateways, logout closes 1008.

Runs inside the Compose network (the server image has httpx and websockets):

    docker compose exec -T app-a python - < web/tools/notify_check.py
"""

import asyncio
import json
import os
import uuid

import httpx
import websockets

API = os.environ.get("CHECK_API", "http://nginx:80")
GATEWAYS = ["ws://gateway-a:8000/v1/ws", "ws://gateway-b:8000/v1/ws"]
ORIGIN = os.environ.get("CLIENT_ORIGIN", "http://localhost:8081")


async def login(client: httpx.AsyncClient, name: str) -> dict:
    reply = await client.post(f"{API}/v1/auth/login", json={"login": name, "password": "player-pass"})
    return {"Authorization": f"Bearer {reply.json()['access_token']}"}


async def connect(client: httpx.AsyncClient, auth: dict, url: str):
    ticket = (await client.post(f"{API}/v1/ws-tickets", headers=auth)).json()["ticket"]
    socket = await websockets.connect(f"{url}?ticket={ticket}", origin=ORIGIN)
    hello = json.loads(await socket.recv())
    print("connected", hello["instance"], hello["user_id"])
    return socket


async def next_notification(socket, timeout: float):
    try:
        return json.loads(await asyncio.wait_for(socket.recv(), timeout))
    except TimeoutError:
        return None


async def main() -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        owner, other = await login(client, "player1"), await login(client, "player2")
        socket_a = await connect(client, owner, GATEWAYS[0])
        socket_b = await connect(client, owner, GATEWAYS[1])
        socket_other = await connect(client, other, GATEWAYS[0])

        reg = await client.post(f"{API}/v1/registrations", headers={**owner, "Idempotency-Key": str(uuid.uuid4())},
                                json={"tournament_id": "t-dota", "nickname": f"p{uuid.uuid4().hex[:10]}"})
        key = str(uuid.uuid4())
        pay = await client.post(f"{API}/v1/registrations/{reg.json()['id']}/payments",
                                headers={**owner, "Idempotency-Key": key})
        again = await client.post(f"{API}/v1/registrations/{reg.json()['id']}/payments",
                                  headers={**owner, "Idempotency-Key": key})
        print("payment", pay.status_code, pay.headers.get("location"), "retry-after", pay.headers.get("retry-after"),
              "| repeat", again.status_code, again.json()["id"] == pay.json()["id"])
        foreign = await client.get(f"{API}{pay.headers['location']}", headers=other)
        print("foreign operation", foreign.status_code)

        while True:
            op = (await client.get(f"{API}{pay.headers['location']}", headers=owner)).json()
            if op["status"] in ("succeeded", "failed"):
                break
            await asyncio.sleep(1)
        print("operation", op["status"], "version", op["version"], op["result"] or op["error"])

        got_a = await next_notification(socket_a, 10)
        got_b = await next_notification(socket_b, 10)
        got_other = await next_notification(socket_other, 3)
        print("gateway-a", got_a and got_a["kind"], "| gateway-b", got_b and got_b["kind"],
              "| other user", got_other)

        await client.post(f"{API}/v1/auth/logout", headers=owner)
        try:
            await asyncio.wait_for(socket_a.recv(), 10)
        except websockets.ConnectionClosed as closed:
            print("after logout closed with", closed.rcvd.code if closed.rcvd else None)
        for socket in (socket_b, socket_other):
            await socket.close()


asyncio.run(main())
