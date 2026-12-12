
import os
import requests
from flask import Flask, request

app = Flask(__name__)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
BASE_URL = f"https://api.telegram.org/bot{TOKEN}" if TOKEN else None
WEBHOOK_URL = "https://signal-pro-ai.onrender.com/webhook"

def telegram(method, data=None):
    if not BASE_URL:
        return None
    response = requests.post(
        f"{BASE_URL}/{method}",
        json=data or {},
        timeout=20
    )
    response.raise_for_status()
    return response.json()

def enviar(chat_id, texto, teclado=None):
    datos = {"chat_id": chat_id, "text": texto}
    if teclado:
        datos["reply_markup"] = teclado
    telegram("sendMessage", datos)

def menu():
    return {
        "keyboard": [
            ["₿ Bitcoin", "EUR/USD"],
            ["GBP/USD", "ORO"],
            ["Comenzar análisis"]
        ],
        "resize_keyboard": True
    }

@app.route("/", methods=["GET"])
def inicio():
    return "SIGNAL PRO AI funcionando"

@app.route("/webhook", methods=["POST"])
def webhook():
    datos = request.get_json(silent=True) or {}
    mensaje = datos.get("message", {})
    chat = mensaje.get("chat", {}).get("id")
    texto = mensaje.get("text", "")

    if not chat:
        return {"ok": True}

    if texto in ["/start", "/comenzar", "Comenzar análisis"]:
        enviar(chat, "🤖 SIGNAL PRO AI\nSelecciona un mercado:", menu())

    elif texto in ["₿ Bitcoin", "EUR/USD", "GBP/USD", "ORO"]:
        enviar(chat, f"Mercado seleccionado: {texto}\n\nEl análisis de precios reales todavía no está activado.", menu())

    else:
        enviar(chat, "Selecciona un mercado en el menú.", menu())

    return {"ok": True}

@app.route("/conectar", methods=["GET"])
def conectar():
    if not BASE_URL:
        return {"ok": False, "error": "Falta el token"}, 500

    resultado = telegram("setWebhook", {"url": WEBHOOK_URL})
    return resultado
