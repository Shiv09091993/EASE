import fitz  # PyMuPDF

def extract_from_bytes(file_bytes):
    doc = fitz.open(stream=file_bytes, filetype="pdf")

    data = {}

    for page in doc:
        widgets = page.widgets()
        if widgets:
            for w in widgets:
                data[w.field_name] = w.field_value

    return {
        "employee": data.get("pernr"),
        "start_date": data.get("begda"),
        "end_date": data.get("endda"),
        "sickness_type": data.get("type")
    }