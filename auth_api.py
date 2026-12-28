import os
from urllib.parse import urlencode
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
import httpx

app = FastAPI(title="Cartel Madrazo Discord Auth API")

DISCORD_CLIENT_ID = os.getenv("DISCORD_CLIENT_ID", "")
DISCORD_CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET", "")
DISCORD_REDIRECT_URI = os.getenv("DISCORD_REDIRECT_URI", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "https://cartel-madrazo-unity-reborn.wispbyte.app")

ALLOWED_ORIGINS = [
    FRONTEND_URL,
    "https://cartel-madrazo-unity-reborn.wispbyte.app",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "client_id_configured": bool(DISCORD_CLIENT_ID),
        "redirect_uri_configured": bool(DISCORD_REDIRECT_URI),
    }


@app.get("/api/auth/discord/login")
async def discord_login(state: str = "unity"):
    if not DISCORD_CLIENT_ID or not DISCORD_REDIRECT_URI:
        raise HTTPException(status_code=500, detail="Missing Discord OAuth env vars")

    params = {
        "client_id": DISCORD_CLIENT_ID,
        "redirect_uri": DISCORD_REDIRECT_URI,
        "response_type": "code",
        "scope": "identify guilds",
        "state": state,
    }
    url = "https://discord.com/oauth2/authorize?" + urlencode(params)
    return RedirectResponse(url=url)


@app.get("/api/auth/discord/callback")
async def discord_callback(code: str = Query(...), state: str = Query("unity")):
    if not DISCORD_CLIENT_ID or not DISCORD_CLIENT_SECRET or not DISCORD_REDIRECT_URI:
        raise HTTPException(status_code=500, detail="Missing Discord OAuth env vars")

    data = {
        "client_id": DISCORD_CLIENT_ID,
        "client_secret": DISCORD_CLIENT_SECRET,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": DISCORD_REDIRECT_URI,
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_res = await client.post("https://discord.com/api/oauth2/token", data=data, headers=headers)
        if token_res.status_code != 200:
            raise HTTPException(status_code=400, detail=f"Discord token error: {token_res.text}")

        token_json = token_res.json()
        access_token = token_json.get("access_token")

        user_res = await client.get(
            "https://discord.com/api/users/@me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_res.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to fetch Discord user")

        user = user_res.json()

    redirect_params = urlencode({
        "auth": "ok",
        "state": state,
        "user_id": user.get("id", ""),
        "username": user.get("username", ""),
        "access_token": access_token or "",
    })
    return RedirectResponse(url=f"{FRONTEND_URL}/?{redirect_params}")