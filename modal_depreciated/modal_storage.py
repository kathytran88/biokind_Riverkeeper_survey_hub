import modal
import pandas as pd
from typing import List, Dict, Any

app = modal.App("survey-storage")

vol = modal.Volume.from_name("Riverkeeper-Surveys-Volume")

image = modal.Image.debian_slim().pip_install("pandas")

CSV_PATH = "/data/data.csv"


@app.function(volumes={"/data": vol}, image=image)
def get_existing_columns() -> Dict[str, Any]:
    """
    Get the column names from existing data in the Modal volume.
    This is used to know what columns new data should be mapped to.
    
    Returns:
        Dict with status and list of existing column names
    """
    try:
        df = pd.read_csv(CSV_PATH)
        # Get question columns (exclude metadata columns)
        metadata_cols = {"survey_id", "respondent_id", "client_key"}
        question_cols = [col for col in df.columns if col not in metadata_cols]
        
        return {
            "status": "success",
            "columns": question_cols,
            "total_columns": len(question_cols),
            "total_rows": len(df)
        }
    except FileNotFoundError:
        return {
            "status": "empty",
            "columns": [],
            "message": "No existing data yet - this will be the first entry"
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@app.function(volumes={"/data": vol}, image=image)
def write_survey_data(submission_data: dict):
    """
    Write survey submission to CSV in Modal volume.
    """
    try:
        csv_path = "/data/data.csv"
        
        row_data = {
            "survey_id": submission_data.get("survey_id"),
            "respondent_id": submission_data.get("respondent_id"),
            "client_key": submission_data.get("client_key"),
        }
        
        responses = submission_data.get("responses", {})
        row_data.update(responses)
        
        df_new = pd.DataFrame([row_data])
        
        # Append to existing or create new
        try:
            df_existing = pd.read_csv(csv_path)
            df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        except FileNotFoundError:
            df_combined = df_new
        
        df_combined.to_csv(csv_path, index=False)
        vol.commit()
        
        return {
            "status": "success",
            "message": f"Saved survey {submission_data.get('survey_id')}",
            "total_rows": len(df_combined)
        }
        
    except Exception as e:
        return {
            "status": "failed",
            "error": str(e)
        }


@app.function(volumes={"/data": vol}, image=image)
def read_survey_data():
    """
    Read summary from Modal volume.
    """
    try:
        csv_path = "/data/data.csv"
        df = pd.read_csv(csv_path)
        
        return {
            "status": "success",
            "num_rows": len(df),
            "num_columns": len(df.columns),
            "columns": list(df.columns),
            "sample_data": df.head(5).to_dict(orient="records")
        }
    except FileNotFoundError:
        return {
            "status": "empty",
            "message": "No data.csv found in volume"
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }