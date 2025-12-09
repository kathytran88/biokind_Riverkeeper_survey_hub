#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 16 23:28:48 2025

@author: emersonfrost


#create modal volume
import modal

app = modal.App("csv-volume-setup")

vol = modal.Volume.from_name("Riverkeeper-Surveys-Volume", create_if_missing = True)

@app.local_entrypoint()
def main():
    print("Volume Created!")
    """

import modal

app = modal.App("csv-volume-setup")

# Create the volume
vol = modal.Volume.from_name("Riverkeeper-Surveys-Volume", create_if_missing=True)

@app.function(volumes={"/data": vol})
def create_volume():
    """Actually create and initialize the volume by using it."""
    import os
    # Just list the directory to force volume creation
    files = os.listdir("/data")
    return f"Volume created! Contents: {files}"

@app.local_entrypoint()
def main():
    result = create_volume.remote()
    print(result)
    print("✓ Volume 'Riverkeeper-Surveys-Volume' is ready!")