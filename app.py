import requests
from flask import Flask, request, jsonify
from azure.cosmos import CosmosClient
import datetime

app = Flask(__name__)

# --- Configuration ---
COSMOS_DB_URL = "https://your-cosmos-url.documents.azure.com:443/"
COSMOS_DB_KEY = "your-primary-key"
DATABASE_NAME = "DojoDatas"
CONTAINER_NAME = "DojoDatas"
AZURE_FUNCTION_URL = "https://your-function-app.azurewebsites.net/api/ProcessAttack"

# Cosmos DB Setup
client = CosmosClient(COSMOS_DB_URL, COSMOS_DB_KEY)
database = client.get_database_client(DATABASE_NAME)
container = database.get_container_client(CONTAINER_NAME)

# --- Helper Function: Find Monster in Gym Data ---
def find_monster_in_gym(gym_data, monster_mid):
    """Pura gym data scan karke specific monster nikalna"""
    for player in gym_data.get("Players", []):
        for time_entry in player.get("TempPlayerData", {}).get("AllMonsters", []):
            for monster in time_entry.get("Monsters", []):
                if monster.get("MID") == monster_mid:
                    return monster, player.get("PID")
    return None, None

@app.route("/player-attack", methods=["POST"])
def player_attack():
    data = request.get_json()
    
    # 1. Unity se data extract karna
    gym_id = data.get("gym_id")
    attacker_pid = data.get("player_id")
    attacker_mid = data.get("monster_id")
    defender_mid = data.get("defender_id")
    attack_id = data.get("attack_id")

    if not all([gym_id, attacker_pid, attacker_mid, defender_mid, attack_id]):
        return jsonify({"error": "Missing parameters"}), 400

    try:
        # 2. Database se Gym ka taaza data uthana
        gym_doc = container.read_item(item=gym_id, partition_key=gym_id)
        
        # 3. Attacker aur Defender ko dhoondna
        attacker_monster, _ = find_monster_in_gym(gym_doc, attacker_mid)
        defender_monster, defender_pid = find_monster_in_gym(gym_doc, defender_mid)

        if not attacker_monster or not defender_monster:
            return jsonify({"error": "Monsters not found in database"}), 404

        # 4. SWITCH LOGIC: Check agar attacker zinda hai
        if attacker_monster.get("CH", 0) <= 0:
            # Player ke saare zinda monsters ki list nikaalna
            player_data = next(p for p in gym_doc["Players"] if p["PID"] == attacker_pid)
            alive_list = [
                {"mid": m["MID"], "name": m["BMN"]} 
                for te in player_data["TempPlayerData"]["AllMonsters"]
                for m in te["Monsters"] if m.get("CH", 0) > 0
            ]
            return jsonify({
                "status": "MUST_SWITCH",
                "message": "Selected monster is defeated!",
                "available": alive_list
            }), 200

        # 5. ATP (Stamina) Check aur update
        attack_valid = False
        for atk_entry in attacker_monster.get("LA", []):
            if attack_id in atk_entry:
                if atk_entry[attack_id]["ATP"] > 0:
                    atk_entry[attack_id]["ATP"] -= 1 # ATP kam kiya
                    attack_valid = True
                    break
                else:
                    return jsonify({"error": "Attack has 0 ATP"}), 400
        
        if not attack_valid:
            return jsonify({"error": "Monster doesn't know this attack"}), 400

        # 6. Azure Function ke liye Payload banana
        # Isme hum defender ka element/type bhi bhejte hain (determine_monster_type use karke)
        azure_payload = {
            "attack_id": attack_id,
            "attacker": {
                "level": attacker_monster.get("CL", 1),
                "ba": attacker_monster.get("BA", 10)
            },
            "defender": {
                "mid": defender_mid,
                "bd": defender_monster.get("BD", 10),
                # Yahan aap apna type detection logic call kar sakte hain
                "type": "Normal" 
            }
        }

        # 7. Azure Function ko request bhejna
        res = requests.post(AZURE_FUNCTION_URL, json=azure_payload, timeout=8)
        
        if res.status_code == 200:
            battle_result = res.json()
            damage = battle_result.get("damage", 0)
            
            # 8. HP Update (Sync with DB)
            defender_monster["CH"] = max(0, defender_monster.get("CH", 0) - damage)
            
            # Timestamp update
            gym_doc["last_updated"] = datetime.datetime.utcnow().isoformat()
            
            # Pura updated object wapas Cosmos DB mein save karna
            container.upsert_item(gym_doc)

            return jsonify({
                "status": "SUCCESS",
                "damage_dealt": damage,
                "defender_new_hp": defender_monster["CH"],
                "message": battle_result.get("message", "Hit!")
            }), 200
        else:
            return jsonify({"error": "Battle Engine Error"}), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)