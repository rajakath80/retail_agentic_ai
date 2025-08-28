"""
Database utilities for fetching archtype-related keyword metadata
"""
import logging
import os
from app.services.db_client import supabase
from typing import List, Dict

logger = logging.getLogger(__name__)

def fetch_persona_keywords() -> List[Dict]:
  """Fetch all persona keywords with scoring metadata from Supabase"""
  response = supabase.table("persona_keywords").select("*").execute()
  if response.data:
    return response.data 
  else:
    logger.error("No data in persona_keywords table") 
    return []
  
def fetch_gifts_data() -> List[Dict]:
  """Fetch all gifts with scoring metadata from Supabase"""
  response = supabase.table("gifts").select("*").execute()
  if response.data:
    return response.data 
  else:
    logger.error("No data in gifts table") 
    return []