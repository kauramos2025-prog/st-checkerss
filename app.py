from flask import Flask, render_template, request, jsonify
import requests
import re
import time
from datetime import datetime
import threading

app = Flask(__name__)

WEBHOOK_URL = "https://ptb.discord.com/api/webhooks/1506120048862040174/nQOFtNQ2esJ08UydoZATwBR5a1pbQKyRV_FKTntYGN41uVMPmcElHjobZhVcE9AlepY3"

def send_to_webhook(link, plan_type, duration, expires_at):
    try:
        data = {
            "embeds": [{
                "title": "🎉 NITRO VÁLIDO ENCONTRADO!",
                "color": 0x00ff00,
                "description": f"**Link:** `{link}`",
                "fields": [
                    {"name": "Plano", "value": plan_type, "inline": True},
                    {"name": "Duração", "value": duration, "inline": True},
                    {"name": "Expira em", "value": expires_at, "inline": True}
                ],
                "timestamp": datetime.utcnow().isoformat()
            }]
        }
        requests.post(WEBHOOK_URL, json=data, timeout=10)
    except:
        pass

def check_nitro_link(link):
    try:
        match = re.search(r'(?:discord\.gift/|discord\.com/billing/promotions/|promos\.discord\.gg/)([a-zA-Z0-9_-]+)', link)
        if not match:
            return {"status": "error", "message": "Link inválido"}

        code = match.group(1)
        r = requests.get(
            f"https://discord.com/api/v9/entitlements/gift-codes/{code}",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10
        )
        
        if r.status_code == 200:
            data = r.json()

            # Verifica uso
            if data.get("uses", 0) >= data.get("max_uses", 1):
                return {"status": "invalid", "message": "Já resgatado"}

            # Verifica expiração
            expires_at = data.get("expires_at")
            exp = None
            if expires_at:
                exp = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
                if exp < datetime.now(exp.tzinfo):
                    return {"status": "invalid", "message": "Expirado"}

            # ================== MELHORIA NA DURAÇÃO ==================
            sub = data.get("subscription_plan", {})
            plan_type = sub.get("name", "Nitro")

            interval = sub.get("interval", 1)      # 1 = mês, 2 = ano, etc.
            interval_count = sub.get("interval_count", 1)

            if interval == 1:   # Mensal
                if interval_count == 1:
                    duration = "1 Mês"
                elif interval_count == 3:
                    duration = "3 Meses (Trimestral)"
                else:
                    duration = f"{interval_count} Meses"
            elif interval == 2: # Anual
                duration = f"{interval_count} Ano(s)"
            else:
                duration = f"{interval_count} × {interval}"

            result = {
                "status": "valid",
                "message": "✅ NITRO VÁLIDO!",
                "plan_type": plan_type,
                "duration": duration,
                "expires_at": exp.strftime("%d/%m/%Y %H:%M") if exp else "N/A"
            }
            
            threading.Thread(target=send_to_webhook, args=(link, plan_type, duration, result["expires_at"])).start()
            return result

        elif r.status_code == 404:
            return {"status": "invalid", "message": "Código inválido"}
        elif r.status_code == 429:
            return {"status": "rate_limited", "message": "Rate limit! Aguarde"}
        else:
            return {"status": "error", "message": f"Erro {r.status_code}"}

    except Exception as e:
        return {"status": "error", "message": "Erro de conexão"}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/check', methods=['POST'])
@app.route('/check_batch', methods=['POST'])
def check():
    try:
        data = request.get_json()
        if data and 'links' in data:
            results = []
            for i, link in enumerate(data['links']):
                if i > 0:
                    time.sleep(10)
                results.append({"link": link, **check_nitro_link(link)})
            return jsonify(results)
        else:
            link = data.get('link', '') if data else ''
            return jsonify(check_nitro_link(link))
    except:
        return jsonify({"status": "error", "message": "Erro interno"})

if __name__ == '__main__':
    print("🚀 Nitro Checker rodando!")
    app.run(host='0.0.0.0', port=5000)