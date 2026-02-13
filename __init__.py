import azure.functions as func
import json
import requests

def main(req: func.HttpRequest) -> func.HttpResponse:
    try:
        data = req.get_json()
        vm_url = "http://YOUR_VM_IP:8000/execute-attack"
        
        # Forwarding to VM Combat Engine
        vm_res = requests.post(vm_url, json=data, timeout=5)
        
        return func.HttpResponse(json.dumps(vm_res.json()), status_code=200)
    except Exception as e:
        return func.HttpResponse(json.dumps({"error": str(e)}), status_code=500)