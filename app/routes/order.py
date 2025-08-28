from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from uuid import uuid4
from datetime import datetime
from app.services.db_client import supabase

router = APIRouter()

#Request model
class OrderRequest(BaseModel):
  user_id: str
  email: str
  shipping_name: str
  shipping_addr: str
  gift_ids: List[str]
  event_date: Optional[str] = None
  comments: Optional[str] = None
  request_callback: bool = False
  reminder: bool = False

@router.post("/order")
def create_order(payload: OrderRequest):
  order_id = str(uuid4())

  #insert into orders
  order_data = {
    "id": order_id,
    "user_id": payload.user_id,
    "email": payload.email,
    "shipping_name": payload.shipping_name,
    "shipping_addr": payload.shipping_addr,
    "event_date": payload.event_date,
    "comments": payload.comments,
    "request_callback": payload.request_callback,
    "reminder": payload.reminder,
    "created_at": datetime.time().isoformat(),  
  }

  response = supabase.table("orders").insert(order_data).execute()
  if response.error:
    raise HTTPException(500, "Failed to create order")
  
  #insert order items
  items = [
    {"id": str(uuid4()), "order_id": order_id, "gift_id": gift_id, "quantity": 1}
    for gift_id in payload.gift_ids
  ]

  response2 = supabase.table("order_items").insert(items).execute()
  if response2.error:
    raise HTTPException(500, "Failed to create order items")
  
  return {"status": "success", "order_id": order_id}


