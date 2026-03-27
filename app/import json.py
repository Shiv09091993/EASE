import json

def main(req):
    body = req.get_json()
    
    task_type = body["taskType"]
    data = body["data"]
    
    # Simulated config (replace with DB later)
    mapping = {
        "employee": "EmpID",
        "date": "Date"
    }
    
    sap_payload = {}
    
    for src, tgt in mapping.items():
        sap_payload[tgt] = data[src]
    
    return {
        "status": "success",
        "payload": sap_payload
    }