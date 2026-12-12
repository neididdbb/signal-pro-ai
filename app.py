
import os
import requests
from flask import Flask, request

app = Flask(__name__)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
BASE_URL = f"https://api.telegram.org/bot{TOKEN}" if TOKEN else None
WEBHOOK_URL = "https://signal-pro-ai.onrender.com/webhook"

# Guarda el mercado seleccionado por cada usuario
mercados = {}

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

def obtener_cierres():
    url = "https://api.binance.com/api/v3/klines"
    respuesta = requests.get(
        url,
        params={
            "symbol": "BTCUSDT",
            "interval": "1m",
            "limit": 100
        },
        timeout=15
    )
    respuesta.raise_for_status()
    velas = respuesta.json()
    return [float(vela[4]) for vela in velas]

def ema(valores, periodo):
    resultado = []
    factor = 2 / (periodo + 1)
    actual = sum(valores[:periodo]) / periodo
    resultado.append(actual)

    for precio in valores[periodo:]:
        actual = precio * factor + actual * (1 - factor)
        resultado.append(actual)

    return resultado

def calcular_rsi(cierres, periodo=14):
    cambios = [
        cierres[i] - cierres[i - 1]
        for i in range(1, len(cierres))
    ]
    ganancias = [max(cambio, 0) for cambio in cambios]
    perdidas = [max(-cambio, 0) for cambio in cambios]

    ganancia = sum(ganancias[:periodo]) / periodo
    perdida = sum(perdidas[:periodo]) / periodo

    for i in range(periodo, len(cambios)):
        ganancia = (
            ganancia * (periodo - 1) + ganancias[i]
        ) / periodo
        perdida = (
            perdida * (periodo - 1) + perdidas[i]
        ) / periodo

    if perdida == 0:
        return 100.0

    fuerza = ganancia / perdida
    return 100 - (100 / (1 + fuerza))

def analizar_bitcoin():
    cierres = obtener_cierres()

    if len(cierres) < 50:
        raise ValueError("No hay suficientes velas.")

    rsi = calcular_rsi(cierres)
    ema12 = ema(cierres, 12)
    ema26 = ema(cierres, 26)

    macd = [
        rapida - lenta
        for rapida, lenta in zip(ema12[-len(ema26):], ema26)
    ]

    senal = ema(macd, 9)
    histograma = macd[-1] - senal[-1]

    if rsi < 35 and histograma > 0:
        decision = "🟢 COMPRA"
    elif rsi > 65 and histograma < 0:
        decision = "🔴 VENDE"
    else:
        decision = "🟡 ESPERAR"

    return (
        f"🤖 SIGNAL PRO AI - BITCOIN\n\n"
        f"Precio BTC: ${cierres[-1]:,.2f} USD\n"
        f"RSI (14): {rsi:.2f}\n"
        f"MACD: {macd[-1]:.4f}\n"
        f"Histograma: {histograma:.4f}\n\n"
        f"Señal: {decision}\n\n"
        "Análisis indicativo de velas públicas BTCUSDT "
        "de 1 minuto. No garantiza resultados y puede "
        "diferir del precio OTC de Pocket Option."
    )

@app.route("/", methods=["GET"])
def inicio():
    return "SIGNAL PRO AI funcionando"

@app.route("/webhook", methods=["POST"])
def webhook():
    datos = request.get_json(silent=True) or {}
    mensaje = datos.get("message", {})
    chat = mensaje.get("chat", {}).get("id")
    texto = mensaje.get("text", "").strip()

    if not chat:
        return {"ok": True}

    if texto in ["/start", "/comenzar"]:
        mercados.pop(chat, None)
        enviar(
            chat,
            "🤖 SIGNAL PRO AI\nSelecciona un mercado:",
            menu()
        )

    elif texto in ["₿ Bitcoin", "EUR/USD", "GBP/USD", "ORO"]:
        mercados[chat] = texto
        enviar(
            chat,
            f"Mercado seleccionado: {texto}\n"
            "Pulsa «Comenzar análisis» para continuar.",
            menu()
        )

    elif texto == "Comenzar análisis":
        mercado = mercados.get(chat)

        if not mercado:
            enviar(chat, "Primero selecciona un mercado.", menu())
        elif mercado == "₿ Bitcoin":
            enviar(chat, "⏳ Analizando precios públicos de Bitcoin...", menu())
            try:
                resultado = analizar_bitcoin()
                enviar(chat, resultado, menu())
            except Exception:
                enviar(
                    chat,
                    "No pude obtener los precios de Bitcoin. "
                    "Inténtalo de nuevo más tarde.",
                    menu()
                )
        else:
            enviar(
                chat,
                f"El análisis real de {mercado} todavía no está configurado.",
                menu()
            )

    else:
        enviar(chat, "Selecciona un mercado en el menú.", menu())

    return {"ok": True}

@app.route("/conectar", methods=["GET"])
def conectar():
    if not BASE_URL:
        return {"ok": False, "error": "Falta el token"}, 500

    return telegram("setWebhook", {"url": WEBHOOK_URL})
