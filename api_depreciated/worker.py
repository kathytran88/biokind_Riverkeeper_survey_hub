import json
import requests
import pandas as pd
import difflib
import re
import io
import os
from typing import Dict, Any, List

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.1-8b-instant"


def dispatch_llm_task(task_id: str, submission_data: Dict[str, Any]) -> str:
    print(f"[MOCK] Dispatching LLM task {task_id}")
    print(f"   Survey ID: {submission_data.get('survey_id')}")
    print(f"   Responses: {len(submission_data.get('responses', {}))} questions")
    return task_id


def check_task_status(task_id: str) -> Dict[str, Any]:
    return {
        "task_id": task_id,
        "status": "pending",
        "message": "Status check not implemented yet"
    }


def call_groq(system: str, user: str, model: str = None) -> str:
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY not set!")
    
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": model or GROQ_MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user}
            ],
            "temperature": 0,
            "max_tokens": 1000
        },
        timeout=60
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def parse_llm_mapping_response(raw_response: str, target_cols: List[str]) -> pd.DataFrame:
    m = re.search(r"```csv\s*(target,source,score[\s\S]*?)```", raw_response, flags=re.I)
    if not m:
        raise ValueError("No CSV block found in LLM response.")
    csv_text = m.group(1)
    
    dfm = pd.read_csv(io.StringIO(csv_text))
    if not {"target", "source", "score"}.issubset(dfm.columns):
        raise ValueError("CSV missing required columns (target, source, score).")
    
    dfm = dfm.astype({"target": "string", "source": "string", "score": "float"})
    dfm["target"] = dfm["target"].str.strip()
    dfm["source"] = dfm["source"].fillna("").str.strip()
    
    dfm = dfm.set_index("target").reindex(target_cols).reset_index()
    dfm["score"] = dfm["score"].fillna(0.0)
    
    return dfm


def apply_fuzzy_fallback(
    mapping_df: pd.DataFrame, 
    source_cols: List[str], 
    cutoff: float = 0.6
) -> pd.DataFrame:
    def best_fuzzy(target: str, pool: List[str], cutoff: float) -> str:
        matches = difflib.get_close_matches(target, pool, n=1, cutoff=cutoff)
        return matches[0] if matches else ""
    
    needs_match = (mapping_df["source"] == "") | mapping_df["source"].isna()
    mapping_df.loc[needs_match, "source"] = mapping_df.loc[needs_match, "target"].apply(
        lambda t: best_fuzzy(t, source_cols, cutoff)
    )
    
    return mapping_df


def deduplicate_mappings(
    mapping_df: pd.DataFrame, 
    source_cols: List[str]
) -> pd.DataFrame:
    used_sources = set()
    rows = []
    
    for _, row in mapping_df.sort_values("score", ascending=False).iterrows():
        source = row["source"]
        
        if source and source not in used_sources:
            used_sources.add(source)
            rows.append(row)
        else:
            available_sources = [s for s in source_cols if s not in used_sources]
            alternatives = difflib.get_close_matches(
                row["target"], 
                available_sources, 
                n=1, 
                cutoff=0.5
            )
            
            if alternatives:
                row["source"] = alternatives[0]
                used_sources.add(alternatives[0])
            
            rows.append(row)
    
    return pd.DataFrame(rows)


def map_columns_with_llm(
    source_cols: List[str], 
    target_cols: List[str],
    model: str = None
) -> Dict[str, str]:
    SYSTEM = (
        "You are a precise data engineer. Match SOURCE column names to TARGET column names by meaning."
        "\nRules:\n"
        "Return ONLY a fenced CSV block with header exactly: target,source,score\n"
        "Include one row for EVERY TARGET (same order as provided). If no match, use empty source and score 0.0.\n"
        "Each TARGET appears exactly once; do not invent names."
    )
    
    USER = f"""SOURCE columns:
{json.dumps(source_cols, ensure_ascii=False)}

TARGET columns:
{json.dumps(target_cols, ensure_ascii=False)}

Output:
```csv
target,source,score
... rows here ...
```"""
    
    print(f"🤖 Calling Groq to map {len(source_cols)} source cols to {len(target_cols)} target cols...")
    raw_response = call_groq(system=SYSTEM, user=USER, model=model)
    
    mapping_df = parse_llm_mapping_response(raw_response, target_cols)
    mapping_df = apply_fuzzy_fallback(mapping_df, source_cols, cutoff=0.6)
    mapping_df = deduplicate_mappings(mapping_df, source_cols)
    
    rename_map = {
        row["source"]: row["target"] 
        for _, row in mapping_df.iterrows() 
        if row["source"]
    }
    
    print(f"✅ Mapped {len(rename_map)} columns")
    return rename_map


async def process_survey_with_llm(
    task_id: str, 
    submission_data: Dict[str, Any],
    target_schema: List[str]
) -> Dict[str, Any]:
    try:
        print(f"Processing survey {submission_data.get('survey_id')} (task: {task_id})")
        
        source_cols = list(submission_data.get("responses", {}).keys())
        
        if not source_cols:
            raise ValueError("No response columns found in submission")
        
        rename_map = map_columns_with_llm(
            source_cols=source_cols,
            target_cols=target_schema
        )
        
        original_responses = submission_data["responses"]
        mapped_responses = {}
        
        for source_col, target_col in rename_map.items():
            if source_col in original_responses:
                mapped_responses[target_col] = original_responses[source_col]
        
        result = {
            "survey_id": submission_data.get("survey_id"),
            "respondent_id": submission_data.get("respondent_id"),
            "mapped_responses": mapped_responses,
            "column_mapping": rename_map,
            "original_column_count": len(source_cols),
            "mapped_column_count": len(mapped_responses)
        }
        
        print(f"Mapping complete: {len(source_cols)} -> {len(mapped_responses)} columns")
        
        return result
        
    except Exception as e:
        print(f"Error processing survey: {e}")
        raise