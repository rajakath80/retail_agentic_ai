import json
import os
import uvicorn
import logging
import logging.config

from dotenv import load_dotenv

#--- 0. Load env variables ---
load_dotenv()

# Required environment variables
REQUIRED_ENV_VARS = [
    "GOOGLE_API_KEY",
    "LANGSMITH_API_KEY",
    "DB_URL",
    "DB_KEY"
]

missing = [key for key in REQUIRED_ENV_VARS if not os.getenv(key)]

if missing:
    raise EnvironmentError(f"Missing required environment variables: {', '.join(missing)}")

# Safe to read after validation
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY")
DB_URL = os.getenv("DB_URL")
DB_KEY = os.getenv("DB_KEY")

# 1) Configure logging in one place:
LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,   # keep existing loggers (like uvicorn)
    "formatters": {
        "default": {
            "format": "%(asctime)s %(name)s %(levelname)s: %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
            "level": "DEBUG",
        },
    },
    "loggers": {
        # Root logger: DEBUG and up
        "": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": True
        },
        # Uvicorn’s main logger
        "uvicorn": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False
        },
        "uvicorn.error": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False
        },
        "uvicorn.access": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False
        },
    },
}

logging.config.dictConfig(LOGGING_CONFIG)

from typing import Any, Dict, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.routes import order
from app.gift_nodes import GiftState, extract_giver_input_node, extract_receiver_input_node, ensure_completion_node, score_personas_node, recommend_gifts_node, recommend_ai_gifts_node

logger = logging.getLogger(__name__)

# Client Request
class ClientRequest(BaseModel):
  user_message: str
  state: GiftState
  locale: Optional[str] = "en"
  user_id: Optional[str] = None

# FastAPI app end point
app = FastAPI(title="retail AI API")

# Enable CORS so clients can call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://retail-frontend-414499709464.us-central1.run.app"
    ],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True
)

app.include_router(order.router)

# todo - enable it
app.add_middleware(
  CORSMiddleware,
  allow_origins=["https://retail-frontend-414499709464.us-central1.run.app", "http://localhost:3000"],
  allow_methods=["GET", "POST", "OPTIONS"],
  allow_headers=["Authorization", "Content-Type"],
  max_age=3600,
)

@app.options("/quiz")
async def quiz_options():
  # CORS preflight response
  headers = {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Authorization, Content-Type",
      "Access-Control-Max-Age": "3600",
  }
  return Response(status_code=200, headers=headers)

@app.post("/quiz", response_class=StreamingResponse)
async def gift_quiz_endpoint(req: ClientRequest):
  """
  SSE endpoint that:
  1) merges user_message via extract_user_input_node
  2) runs ensure_completion_node (asks upto 3 missing questions via ask_user)
  3) if fully answered -> score_gifts_node (scored event), then recommendations for gift
  """
  state = req.state
  #update user_message inside GiftState
  state.user_message = req.user_message

  #1 Extract Gift Giver inputs
  try:
    state = extract_giver_input_node(state)
  except Exception as e:
    return StreamingResponse(event_stream_error(f"Extraction error: {e}"), media_type="text/event-stream")

  #2 Extract Gift Receiver inputs
  try:
    state = extract_receiver_input_node(state)
  except Exception as e:
    return StreamingResponse(event_stream_error(f"Extraction error: {e}"), media_type="text/event-stream")

  #3 ensure completion node
  state = ensure_completion_node(state, locale=req.locale or "en")
  if state.ask_user:
    return StreamingResponse(event_stream_ask(state), media_type="text/event-stream")

  #4 score
  try:
    state = score_personas_node(state)
  except Exception as e:
    return StreamingResponse(event_stream_error(f"Scoring error: {e}"), media_type="text/event-stream")
  
  #5 recommend
  try:
    state = recommend_ai_gifts_node(state)
  except Exception as e:
    return StreamingResponse(event_stream_error(f"Recommendation error: {e}"), media_type="text/event-stream")

  #5 Emit "scored" then "recommendations"
  return StreamingResponse(event_stream_scored_and_recommend(state), media_type="text/event-stream")

# SSE helper - ask_user
def event_stream_ask(state: GiftState):
  payload = {
    "type": "ask_user",
    "question": state.ask_user,
    "state": state.model_dump()
  }
  yield f"data: {json.dumps(payload)}\n\n"

# Helper for error
def event_stream_error(message: str):
  payload = {"type": "error", "payload": {"message": message}}
  yield f"data: {json.dumps(payload)}\n\n"

# Helper for score and recommendation
def event_stream_scored_and_recommend(state: GiftState):
  #a score event
  score_payload = {"type": "score", "gifter_personas": state.gifter_persona_scores, "receiver_personas": state.receiver_persona_scores, "state": state.model_dump()}
  yield f"data: {json.dumps(score_payload)}\n\n"

  #b recommendations event
  # Convert each GiftRecommendation into a plain dict via .model_dump()
  recs_as_dicts = [ item.model_dump() for item in state.recommendations ]
  rec_payload = {"type": "gifts", "gifts": recs_as_dicts, "state": state.model_dump()}
  yield f"data: {json.dumps(rec_payload)}\n\n"

#run directly, start uvicorn
if __name__ == "__main__":
  #todo - set reload to false for production
  uvicorn.run("app.main:app", host="0.0.0.0", port=8080, log_level="debug")
  #reload=True,