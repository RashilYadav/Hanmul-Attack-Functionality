from flask import Flask, request, jsonify
import random

app = Flask(__name__)

# Attack DB
ATTACK_DATA = {
    "A31": {"type": "Fire", "power": 40},
    "A52": {"type": "Water", "power": 45},
    "A77": {"type": "Grass", "power": 35}
}

# Type Chart
WEAKNESS = {
    "Fire": {"strong": "Grass", "weak": "Water"},
    "Water": {"strong": "Fire", "weak": "Grass"},
    "Grass": {"strong": "Water", "weak": "Fire"}
}

@app.route("/execute-attack", methods=["POST"])
def execute():
    data = request.get_json()
    atk_id = data["attack_id"]
    attacker = data["attacker_stats"]
    defender = data["defender_stats"]
    
    atk_info = ATTACK_DATA.get(atk_id, {"type": "Normal", "power": 30})
    multiplier = 1.0
    msg = "Normal Hit"

    # Type Logic
    if defender["type"] == WEAKNESS.get(atk_info["type"], {}).get("strong"):
        multiplier = 1.5
        msg = "Super Effective!"
    elif defender["type"] == WEAKNESS.get(atk_info["type"], {}).get("weak"):
        multiplier = 0.5
        msg = "Not very effective..."

    # Damage Formula
    damage = int((atk_info["power"] * (attacker["ba"] / defender["bd"])) * multiplier)
    damage += random.randint(2, 6)

    return jsonify({"damage": damage, "message": msg})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)