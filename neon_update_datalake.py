#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  1 13:46:16 2025

@author: emersonfrost
"""

#neon --> accessing the datalake
from sqlalchemy import create_engine
from sqlalchemy import text
import pandas as pd
import os

# Get connection string from environment variable (set via Modal secrets)
# Falls back to NEON_DATABASE_URL env var
connection_string = os.environ.get(
    "NEON_DATABASE_URL",
    "postgresql://neondb_owner:npg_0ubdmXRjMGk9@ep-aged-flower-ahmvoz21-pooler.c-3.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
)

_engine = None
def getengine():
    global _engine
    if _engine is None:
        _engine = create_engine(connection_string)
    return _engine


def update_neon_table(engine, name_of_neon_table, new_df, survey_name):
    """
    Updates Neon DATALAKE with flexible schema.
    
    Parameters:
        engine: SQLAlchemy engine
        name_of_neon_table: Name of the datalake table (e.g., "datalake_table")
        new_df: DataFrame with raw survey data
        survey_name: Survey name
    """
    try:
        # Load existing df
        existing_df = pd.read_sql(f"SELECT * FROM {name_of_neon_table}", engine)

        # Add new columns to Neon table if they don't exist
        with engine.connect() as conn:
            for col in new_df.columns:
                conn.execute(text(f"""
                    ALTER TABLE {name_of_neon_table}
                    ADD COLUMN IF NOT EXISTS "{col}" TEXT
                """))
            conn.commit()

        # Append new rows to Neon table
        new_df.to_sql(name_of_neon_table, engine, if_exists="append", index=False)

        return {
            "status": "success",
            "message": f"{name_of_neon_table} datalake updated",
            "old_shape": existing_df.shape,
            "new_rows_added": new_df.shape[0]
        }

    except Exception as e:
        return {"status": "error", "error": str(e)}


def update_warehouse(engine, warehouse_table_name, mapped_df, base_schema_columns):
    """
    Updates Neon WAREHOUSE with FIXED schema (mapped to base schema).
    
    Parameters:
        engine: SQLAlchemy engine
        warehouse_table_name: Name of warehouse table (e.g., "datawarehouse_table")
        mapped_df: DataFrame with columns already mapped to base schema
        base_schema_columns: List of fixed schema column names
    """
    try:
        # Ensure table exists with all base schema columns
        try:
            existing_df = pd.read_sql(f"SELECT * FROM {warehouse_table_name}", engine)
        except:
            # Table doesn't exist - create it
            existing_df = pd.DataFrame(columns=base_schema_columns)
        
        # Create warehouse DataFrame with FIXED schema
        warehouse_df = pd.DataFrame(index=mapped_df.index)
        
        # Populate only base schema columns
        for col in base_schema_columns:
            if col in mapped_df.columns:
                warehouse_df[col] = mapped_df[col]
            else:
                warehouse_df[col] = pd.NA
        
        # Add columns to warehouse table if they don't exist (one-time schema setup)
        with engine.connect() as conn:
            for col in base_schema_columns:
                conn.execute(text(f"""
                    ALTER TABLE {warehouse_table_name}
                    ADD COLUMN IF NOT EXISTS "{col}" TEXT
                """))
            conn.commit()
        
        # Append new rows to warehouse
        warehouse_df.to_sql(warehouse_table_name, engine, if_exists="append", index=False)
        
        return {
            "status": "success",
            "message": f"{warehouse_table_name} warehouse updated with fixed schema",
            "new_rows_added": warehouse_df.shape[0],
            "schema_columns": len(base_schema_columns)
        }
    
    except Exception as e:
        return {"status": "error", "error": str(e)}


def display_datalake_summary(engine, name_of_neon_table):
    """
    Parameters - engine and the name of table
    Objective - print out summary statistics of the existing neon datalake
    Returns - none, other than print statements
    """
    
    try:
        #access dataframe as pandas for stats
        existing_df = pd.read_sql(f"SELECT * FROM {name_of_neon_table}", engine) 
        
        #return summary stats
        return {
            "status": "success",
            "table_name": name_of_neon_table, 
            "num_rows": existing_df.shape[0],
            "num_columns": existing_df.shape[1],
            "columns": list(existing_df.columns),
            "sample_data": existing_df.to_dict(orient="records")
        }
    
    #didn't open neon dataframe
    except Exception as e: 
        return {
            "status": "failed",
            "message": f"unable to access neon table named {name_of_neon_table}",
            "error": str(e)
        }


def display_warehouse_summary(engine, warehouse_table_name):
    """
    Query warehouse table with fixed schema.
    
    Parameters:
        engine: SQLAlchemy engine
        warehouse_table_name: Name of warehouse table (e.g., "datawarehouse_table")
    
    Returns:
        Dict with warehouse summary stats and sample data
    """
    try:
        # Read warehouse with fixed schema
        warehouse_df = pd.read_sql(f"SELECT * FROM {warehouse_table_name}", engine)
        
        # Get unique constituent IDs (canonical key per coding instructions)
        unique_constituents = warehouse_df['Constituent ID'].nunique() if 'Constituent ID' in warehouse_df.columns else 0
        
        return {
            "status": "success",
            "table_name": warehouse_table_name,
            "num_rows": warehouse_df.shape[0],
            "num_columns": warehouse_df.shape[1],
            "unique_constituents": int(unique_constituents),
            "columns": list(warehouse_df.columns),
            "sample_data": warehouse_df.head(5).to_dict(orient="records")
        }
    
    except Exception as e:
        return {
            "status": "failed",
            "message": f"Unable to access warehouse table {warehouse_table_name}",
            "error": str(e)
        }


def query_warehouse_by_constituent(engine, warehouse_table_name, constituent_id):
    """
    Query warehouse for a specific Constituent ID (canonical key).
    
    Parameters:
        engine: SQLAlchemy engine
        warehouse_table_name: Name of warehouse table
        constituent_id: Value to filter on (normalized to string per coding instructions)
    
    Returns:
        DataFrame with all rows for that constituent
    """
    try:
        # Normalize constituent_id per coding instructions pattern
        constituent_id = str(constituent_id).strip()
        
        query = f"""
            SELECT * FROM {warehouse_table_name}
            WHERE "Constituent ID" = :constituent_id
        """
        
        result_df = pd.read_sql(query, engine, params={"constituent_id": constituent_id})
        
        return {
            "status": "success",
            "constituent_id": constituent_id,
            "num_rows": result_df.shape[0],
            "data": result_df.to_dict(orient="records")
        }
    
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


def getdatalakename():
    return "datalake_table"

def getwarehousename():
    return "datawarehouse_table"

def getconnectionstring():
    return connection_string
#in front-end: select which existing survey (no nans)
    #then it will have options for displays + able to access the entire table + summary
#list of functions for displays: 
    #statistics on numeric columns (distribution, mean, (if boolean then number of 0s and 1s))
    #display free responses (for example general comments)
    #events or web --> look at columns with those specific starts... display stats for those
    #display table for survey (only columns in certain survey... drop nan rows)