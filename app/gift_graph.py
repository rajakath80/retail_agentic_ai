import os
import logging
from dotenv import load_dotenv

#--- 0. Load env variables ---
load_dotenv()

from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.runnables import RunnableLambda

from app.gift_nodes import (GiftState, extract_giver_input_node, extract_receiver_input_node, ensure_completion_node, score_personas_node, recommend_gifts_node)
from app.utils.llm_utils import llm

#--- 1. Configure logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s: %(message)s"
)
logger = logging.getLogger(__name__)

# Build and compile the Langgraph
def build_gift_graph():
  graph = StateGraph(state_schema=GiftState)

  graph.add_node("extract_giver_input", RunnableLambda(lambda state: extract_giver_input_node(state)))
  graph.add_node("extract_receiver_input", RunnableLambda(lambda state: extract_receiver_input_node(state)))
  graph.add_node("ensure_completion", RunnableLambda(lambda state: ensure_completion_node(state, locale="en")))
  graph.add_node("score_gifts", RunnableLambda(lambda state: score_personas_node(state)))
  graph.add_node("recommend_gifts", RunnableLambda(lambda state: recommend_gifts_node(state)))

  graph.set_entry_point("extract_user_input")

  graph.add_edge("extract_user_input", "ensure_completion")
  graph.add_conditional_edges("ensure_completion", lambda state: "ask_user" if state.ask_user else "score_gifts", 
                              {
                                "ask_user": END,
                                "score_gifts": "score_gifts"
                              })
  
  graph.add_edge("score_gifts", "recommend_gifts")
  graph.add_edge("recommend_gifts", END)

  return graph.compile()

# Allow direct testing
if __name__ == "__main__":
  gift_graph = build_gift_graph()
  initial = GiftState()
  initial.ask_user = "Hello I need a gift suggestion. I am Pete, from India. Male. Age; 40, occasion is birthday. recipient is my wife. she is female. name is Maria. Her date of birth is 25.05.1990, love to gift Samsung products, budget: 1000AED, weekend: loves to read books. passion about english literature. cultural aspects: indian. avoid: meat related products."
  result = gift_graph.invoke(initial)
  print("result: ", result)
  print("ask_user: ", result["ask_user"])

