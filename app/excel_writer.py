import pandas as pd
import os

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
FILE_PATH = os.path.join(BASE_DIR, "data", "output.xlsx")


def write_to_excel(data):
    df = pd.DataFrame([data])

    try:
        existing = pd.read_excel(FILE_PATH)
        df = pd.concat([existing, df], ignore_index=True)
    except:
        pass

    df.to_excel(FILE_PATH, index=False)

    print(f"Excel saved at: {FILE_PATH}")