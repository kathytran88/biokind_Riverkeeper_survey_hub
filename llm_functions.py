#!/usr/bin/env python3
"""
LLM processing functions for survey column mapping.
Separated from main Modal app for better organization.
"""
import pandas as pd
import json
import os


def call_groq(system: str, user: str, model: str = None) -> str:
    """Call Groq LLM for column name mapping."""
    import requests
    
    groq_key = os.environ.get("GROQ_API_KEY", "")
    if not groq_key:
        raise ValueError("GROQ_API_KEY not set in Modal secrets!")
    
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {groq_key}",
            "Content-Type": "application/json"
        },
        json={
            "model": model or "llama-3.1-8b-instant",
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


def parse_llm_mapping_response(raw_response: str, target_cols: list) -> pd.DataFrame:
    """Parse LLM response and extract column mappings."""
    import re
    import io
    
    # Extract CSV block from markdown-style code fence
    m = re.search(r"```csv\s*(target,source,score[\s\S]*?)```", raw_response, flags=re.I)
    if not m:
        raise ValueError("No CSV block found in LLM response.")
    csv_text = m.group(1)
    
    # Parse CSV
    dfm = pd.read_csv(io.StringIO(csv_text))
    if not {"target", "source", "score"}.issubset(dfm.columns):
        raise ValueError("CSV missing required columns (target, source, score).")
    
    # Clean up types and values
    dfm = dfm.astype({"target": "string", "source": "string", "score": "float"})
    dfm["target"] = dfm["target"].str.strip()
    dfm["source"] = dfm["source"].fillna("").str.strip()
    dfm["score"] = dfm["score"].fillna(0.0)
    
    # Remove duplicate targets (keep highest score)
    dfm = dfm.sort_values("score", ascending=False).drop_duplicates(subset=["target"], keep="first")
    
    # Ensure all target columns are present
    dfm = dfm.set_index("target").reindex(target_cols).reset_index()
    dfm["score"] = dfm["score"].fillna(0.0)
    dfm["source"] = dfm["source"].fillna("")
    
    return dfm


def apply_fuzzy_fallback(mapping_df: pd.DataFrame, source_cols: list, cutoff: float = 0.6) -> pd.DataFrame:
    """Fill in missing mappings using fuzzy string matching."""
    import difflib
    
    def best_fuzzy(target: str, pool: list, cutoff: float) -> str:
        matches = difflib.get_close_matches(target, pool, n=1, cutoff=cutoff)
        return matches[0] if matches else ""
    
    # Fill in empty source columns with fuzzy matches
    needs_match = (mapping_df["source"] == "") | mapping_df["source"].isna()
    mapping_df.loc[needs_match, "source"] = mapping_df.loc[needs_match, "target"].apply(
        lambda t: best_fuzzy(t, source_cols, cutoff)
    )
    
    return mapping_df


def map_columns_with_llm(source_cols: list, target_cols: list, model: str = None) -> dict:
    """Use LLM + fuzzy matching to map source columns to target schema."""
    
    # Build LLM prompt
    SYSTEM = (
        "You are a data engineer merging survey columns. Match SOURCE column names to TARGET column names by SEMANTIC MEANING."
        "\n\nIMPORTANT RULES:\n"
        "1. Match columns that ask about the SAME TOPIC even if worded differently\n"
        "2. 'Have you noticed pollution?' and 'Have you seen dirty water?' should MATCH (both about observing water issues)\n"
        "3. 'Are you satisfied?' and 'Are you happy?' should MATCH (both about satisfaction)\n"
        "4. 'Do you support cleanup?' and 'Do you support river activities?' should MATCH (both about supporting actions)\n"
        "5. Be AGGRESSIVE about matching - only leave unmatched if topics are completely different\n"
        "6. Score 0.6+ means good semantic match, 0.4-0.6 means partial match, below 0.4 means no match\n"
        "\nReturn ONLY a fenced CSV block with header exactly: target,source,score\n"
        "Include one row for EVERY TARGET. If no match, use empty source and score 0.0.\n"
        "Each TARGET appears exactly once; do not invent names."
    )
    
    USER = f"""Match these SOURCE columns to TARGET columns by meaning (be aggressive about matching similar topics):

SOURCE columns (new data):
{json.dumps(source_cols, ensure_ascii=False)}

TARGET columns (existing data warehouse):
{json.dumps(target_cols, ensure_ascii=False)}

Output:
```csv
target,source,score
... rows here ...
```"""
    
    # Call LLM with verbose logging
    print(f"Calling Groq LLM to map {len(source_cols)} source cols to {len(target_cols)} target cols...")
    print(f"LLM REQUEST:")
    print(f"System prompt: {SYSTEM[:200]}...")
    print(f"User prompt: {USER[:500]}...")
    
    raw_response = call_groq(system=SYSTEM, user=USER, model=model)
    
    print(f"LLM RESPONSE:")
    print(f"Raw response length: {len(raw_response)} chars")
    print(f"Response preview: {raw_response[:1000]}")
    if len(raw_response) > 1000:
        print(f"...truncated ({len(raw_response) - 1000} more chars)")
    print("=" * 80)
    
    # Parse response
    mapping_df = parse_llm_mapping_response(raw_response, target_cols)
    
    # Apply fuzzy fallback for missing mappings
    mapping_df = apply_fuzzy_fallback(mapping_df, source_cols, cutoff=0.4)
    
    # Build final mapping dictionary (source -> target)
    rename_map = {
        row["source"]: row["target"] 
        for _, row in mapping_df.iterrows() 
        if row["source"]
    }
    
    print(f"FINAL MAPPING ({len(rename_map)} mappings):")
    for source, target in rename_map.items():
        print(f"  '{source}' → '{target}'")
    print("=" * 80)
    
    return rename_map