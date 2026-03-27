import azure.functions as func
import json
import sqlite3
import time
import os

from app.extractor import extract_from_bytes

app = func.FunctionApp()

# BASE PATH (VERY IMPORTANT)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "ease.db")

print("DB PATH:", DB_PATH)


# 🔷 CLASSIFIER
def classify_request(req):
    content_type = req.headers.get("Content-Type", "")

    if "application/pdf" in content_type:
        return "C2_PDF"

    try:
        body = req.get_json()
        if body.get("taskType") and body.get("data"):
            return "C1_JSON"
    except:
        pass

    return "C3_INVALID"


# DB CONFIG
def get_config(task_type):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT source_field, target_field, endpoint, method
        FROM CONFIG
        WHERE task_type = ?
    """, (task_type,))

    rows = cursor.fetchall()
    conn.close()

    return rows


# LOGGING
def log_to_db(task, request, response, status, error=None):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO MONITORING (task_type, request, response, status, error)
        VALUES (?, ?, ?, ?, ?)
    """, (
        task,
        json.dumps(request),
        json.dumps(response),
        status,
        error
    ))

    conn.commit()
    conn.close()


#  SAP SIMULATION
def call_sap(payload):
    if payload.get("EmpID") == "FAIL":
        raise Exception("SAP failure simulated")

    return {"message": "SAP success", "data": payload}


def call_sap_with_retry(payload):
    for _ in range(3):
        try:
            return call_sap(payload), "SUCCESS"
        except Exception:
            time.sleep(1)

    return {"error": "SAP failed"}, "FAILED"


# MAIN FUNCTION
@app.route(route="processTicket", methods=["POST"], auth_level=func.AuthLevel.ANONYMOUS)
def processTicket(req: func.HttpRequest) -> func.HttpResponse:
    try:
        case_type = classify_request(req)

        # CASE 1 → JSON INPUT
        if case_type == "C1_JSON":
            body = req.get_json()
            task_type = body.get("taskType")
            data = body.get("data")

        # CASE 2 → PDF INPUT
        elif case_type == "C2_PDF":
            file_bytes = req.get_body()

            extracted = extract_from_bytes(file_bytes)

            task_type = "SICK_REGISTRATION"
            data = extracted

        #  INVALID INPUT
        else:
            response = {
                "status": "FAILED",
                "message": "Invalid input (send JSON or PDF)"
            }
            return func.HttpResponse(json.dumps(response), mimetype="application/json")

        #  DB LOOKUP
        config_rows = get_config(task_type)

        if not config_rows:
            response = {
                "status": "FAILED",
                "message": "No mapping found in DB"
            }
            log_to_db(task_type, data, response, "FAILED", "No mapping")
            return func.HttpResponse(json.dumps(response), mimetype="application/json")

        # VALIDATION
        missing = [row[0] for row in config_rows if data.get(row[0]) is None]

        if missing:
            response = {
                "status": "FAILED",
                "missing_fields": missing
            }
            log_to_db(task_type, data, response, "FAILED", "Missing fields")
            return func.HttpResponse(json.dumps(response), mimetype="application/json")

        # TRANSFORM → ODATA
        output = {}
        endpoint = None
        method = None

        for row in config_rows:
            source, target, ep, m = row
            output[target] = data.get(source)
            endpoint = ep
            method = m

        odata_request = {
            "endpoint": endpoint,
            "method": method,
            "payload": output
        }

        #  SAP CALL
        sap_response, status = call_sap_with_retry(output)

        # FINAL RESPONSE
        final_response = {
            "status": status,
            "input_type": case_type,
            "task_type": task_type,
            "input_data": data,
            "odata_request": odata_request,
            "sap_response": sap_response
        }

        log_to_db(task_type, data, final_response, status)

        return func.HttpResponse(
            json.dumps(final_response),
            mimetype="application/json"
        )

    except Exception as e:
        error_response = {
            "status": "ERROR",
            "message": str(e)
        }

        log_to_db("UNKNOWN", {}, error_response, "ERROR", str(e))

        return func.HttpResponse(str(e), status_code=500)