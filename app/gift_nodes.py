import logging
import os
from typing import Optional, List, Dict, Any, Tuple
from pydantic import BaseModel, Field, RootModel

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.db.get import fetch_persona_keywords, fetch_gifts_data
from app.scoring import compute_persona_scores, compute_gift_score
from app.utils.llm_utils import llm
from app.messages import MESSAGES, get_label, get_template

from app.persona import classify_personas

#logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# 1) Shared state schemas

class GiftItem(BaseModel):
  id: str
  name: str
  description: str
  price: float
  reason: Optional[str] = None
  image_url: Optional[str] = None

class GiftItemList(RootModel[List[GiftItem]]):
  pass

class GiftState(BaseModel):
  gifter_name: Optional[str] = None                           #Q2
  gifter_gender: Optional[str] = None                         #Q3
  gifter_age: Optional[int] = None                            #Q4
  your_culture: Optional[str] = None                          #Q5
  which_gifts_enjoy_giving: Optional[List[str]] = None        #Q6
  occasion: Optional[List[str]] = None                        #Q7
  budget: Optional[float] = None                              #Q8

  receiver_name: Optional[str] = None                           #Q9
  receiver_gender: Optional[str] = None                         #Q10
  relationship: Optional[str] = None                            #Q11
  date_of_birth: Optional[str] = None                           #Q12
  free_weekend_activities: Optional[List[str]] = None           #Q13
  passions: Optional[List[str]] = None                           #Q14
  gift_type_recipient_love: Optional[List[str]] = None          #Q15
  dietary_cultural_limitations: Optional[List[str]] = None      #Q16
  gifts_to_avoid: Optional[List[str]] = None                    #Q17

  gifter_persona_scores: Dict[str, float] = Field(default_factory=dict)
  gifter_matched_keywords: List[str] = Field(default_factory=list)

  receiver_persona_scores: Dict[str, float] = Field(default_factory=dict)

  matched_keywords: List[str] = Field(default_factory=list)

  recommendations: List[GiftItem] = Field(default_factory=list)

  ask_user: Optional[str] = None
  user_message: Optional[str] = None

# 2) LLM-based extraction
class ExtractedFields(BaseModel):
  gifter_name: str
  gifter_gender: str
  gifter_age: int
  your_culture: str
  which_gifts_enjoy_giving: List[str]
  occasion: List[str]
  budget: float
  receiver_name: str
  receiver_gender: str
  relationship: str
  date_of_birth: str
  free_weekend_activities: List[str]
  passions:  List[str]
  gift_type_recipient_love: List[str]
  dietary_cultural_limitations: List[str]
  gifts_to_avoid: List[str]

extract_parser = PydanticOutputParser(pydantic_object=ExtractedFields)

extract_prompt = PromptTemplate.from_template(get_template("en", "extract_template")) #todo - get locale?

def build_field_extraction_chain():
  chain = (
    {
      "user_input": lambda d: d["text"],
      "format_instructions": lambda _: extract_parser.get_format_instructions(),
    }
    | extract_prompt
    | llm
    | extract_parser
  )
  return chain

def extract_giver_input_node(state: GiftState):
  """
  Run the LLM chain on state.ask_user to fill any fields from Q2-Q10
  Merge non-empty results into state; then clear ask_user.
  """
  user_message = state.user_message or ""
  chain = build_field_extraction_chain()
  parsed: ExtractedFields = chain.invoke({"text": user_message})
  
  logger.debug("giver parsed: %s", parsed)

  if parsed.gifter_name:
    state.gifter_name = parsed.gifter_name
  if parsed.gifter_gender:
    state.gifter_gender = parsed.gifter_gender.lower()
  if parsed.gifter_age:
    raw_val = parsed.gifter_age
    # Always convert to string
    val_str = str(raw_val)
    try:
      state.gifter_age = int(val_str.strip())
      logger.debug("gifter_age: %f", state.gifter_age)
    except Exception as e:
      logger.debug("budget conversion error: %s", val_str)
      state.gifter_age = None
  if parsed.your_culture:
    state.your_culture = parsed.your_culture.lower()
  if parsed.which_gifts_enjoy_giving:
    state.which_gifts_enjoy_giving = [kw.lower() for kw in parsed.which_gifts_enjoy_giving]
  if parsed.occasion:
    state.occasion = [kw.lower() for kw in parsed.occasion]
  if parsed.budget:
    raw_val = parsed.budget
    # Always convert to string first, so that .replace() won't blow up on floats
    val_str = str(raw_val)
    try:
      state.budget = float(val_str.replace("$", "").strip()) #todo - currency?
      logger.debug("budget: %f", state.budget)
    except Exception as e:
      logger.debug("budget conversion error: %s", val_str)
      state.budget = None

  return state

def extract_receiver_input_node(state: GiftState):
  """
  Run the LLM chain on state.ask_user to fill any fields from Q2-Q10
  Merge non-empty results into state; then clear ask_user.
  """
  user_message = state.user_message or ""
  chain = build_field_extraction_chain()
  parsed: ExtractedFields = chain.invoke({"text": user_message})
  
  logger.debug("receiver parsed: %s", parsed)

  if parsed.receiver_name:
    state.receiver_name = parsed.receiver_name.lower()
  if parsed.receiver_gender:
    state.receiver_gender = parsed.receiver_gender.lower()
  if parsed.relationship:
    state.relationship = parsed.relationship.lower()
  if parsed.date_of_birth:
    state.date_of_birth = parsed.date_of_birth.lower()
  if parsed.free_weekend_activities:
    state.free_weekend_activities = [kw.lower() for kw in parsed.free_weekend_activities]
  if parsed.passions:
    state.passions = [kw.lower() for kw in parsed.passions]
  if parsed.gift_type_recipient_love:
    state.gift_type_recipient_love = [kw.lower() for kw in parsed.gift_type_recipient_love]
  if parsed.dietary_cultural_limitations:
    state.dietary_cultural_limitations = [kw.lower() for kw in parsed.dietary_cultural_limitations]
  if parsed.gifts_to_avoid:
    state.gifts_to_avoid = [kw.lower() for kw in parsed.gifts_to_avoid]

  state.ask_user = None
  return state


# 3) ensure_completion_node (ask max 3 via LLM-template)
def ensure_completion_node(state: GiftState, locale: str) -> GiftState:
  """
  Identify which Q2-Q17 are still missing. 
  If any ask up to three via a conversational prompt
  """
  logger.debug("state: %s", state)

  missing_info = []

  if not state.gifter_name:
    missing_info.append("gifter_name")
  if not state.gifter_gender:
    missing_info.append("gifter_gender")
  if state.gifter_age is None:
    missing_info.append("gifter_age")
  if not state.your_culture:
    missing_info.append("your_culture")
  if not state.which_gifts_enjoy_giving:
    missing_info.append("which_gifts_enjoy_giving")
  if not state.occasion:
    missing_info.append("occasion")
  if state.budget is None:
    missing_info.append("budget")
  if not state.receiver_name:
    missing_info.append("receiver_name")
  if not state.receiver_gender:
    missing_info.append("receiver_gender")
  if not state.relationship:
    missing_info.append("relationship")
  if not state.date_of_birth:
    missing_info.append("date_of_birth")
  if not state.free_weekend_activities:
    missing_info.append("free_weekend_activities")
  if not state.passions:
    missing_info.append("passions")
  if not state.gift_type_recipient_love:
    missing_info.append("gift_type_recipient_love")
  if not state.dietary_cultural_limitations:
    missing_info.append("dietary_cultural_limitations")
  if not state.gifts_to_avoid:
    missing_info.append("gifts_to_avoid")

  logger.debug("missing_info: %s", missing_info)

  if missing_info:
    #ask upto 2 follow up questions
    to_ask = missing_info[:2]
    #convert fiels names to labels
    labels = [get_label(locale, f) for f in to_ask]
    #compose a comma-separated list
    fields_str = ", ".join(labels)
    #format templates
    template = get_template(locale, "conversational_ask_template")
    prompt = template.format(fields=fields_str)

    response = llm.generate([[HumanMessage(content=prompt)]])
    state.ask_user = response.generations[0][0].text.strip()
  else:
    state.ask_user = None
  
  return state

def populate_answers(state: GiftState):
  return {
    "gifter_name": state.gifter_name or '',
    "gifter_gender": state.gifter_gender or '',
    "gifter_age": state.gifter_age or 0,
    "your_culture": state.your_culture or '',
    "which_gifts_enjoy_giving": state.which_gifts_enjoy_giving or [],
    "occasion": state.occasion or "",
    "budget": state.budget or 0.0,
    "receiver_name": state.receiver_name or '',
    "receiver_gender": state.receiver_gender or '',
    "relationship": state.relationship or '',
    "date_of_birth": state.date_of_birth or '',
    "free_weekend_activities": state.free_weekend_activities or [],
    "passions": state.passions or [],
    "gift_type_recipient_love": state.gift_type_recipient_love or [],
    "dietary_cultural_limitations": state.dietary_cultural_limitations or [],
    "gifts_to_avoid": state.gifts_to_avoid or []
  }

# 4) score_gifts_node
def score_personas_node(state: GiftState) -> GiftState:
  """
  Once all Q2-Q10 are answered, compute persona_score + matched_keywords
  """
  answers = populate_answers(state)

  # keywords = fetch_persona_keywords()
  # scores_dict, matched_list = compute_persona_scores(answers, keywords)
  gifter_persona_personas = classify_personas(state.which_gifts_enjoy_giving + state.passions + state.gift_type_recipient_love)
  receiver_persona_personas = classify_personas(state.free_weekend_activities + state.passions + state.gift_type_recipient_love)

  state.gifter_persona_scores = gifter_persona_personas
  state.receiver_persona_scores = receiver_persona_personas

  # state.matched_keywords = matched_list # todo - matched key words
  
  return state


#6) recommend_custom_gifts_node
def recommend_gifts_node(state: GiftState):
  """
  Langgraph node to recommend gifts based on user inputs & gifts database
  Filters, score and selects top N gifts
  """
  print("here in recommend gifts node")

  answers = populate_answers(state)
  gifts_db = fetch_gifts_data()

  print("filtering gifts for these answers:", answers)

  #1. filter gifts based on budget, effort and risk preferences
  filtered_gifts = [
    gift for gift in gifts_db
    if gift['price'] <= answers['budget']
    #and gift['effort_level'].lower() == answers['effort'].lower()
    #and gift['risk_level'].lower() == answers['risk'].lower()
  ]

  print("filtered gifts: ", filtered_gifts)

  #2. score each gift using rule-based logic
  scored = sorted(
    filtered_gifts, 
    key = lambda g: compute_gift_score(g, answers),
    reverse=True) #highest first
  
  print("scored gifts: ", scored)

  #3 select top 10 recommendations
  top_gifts = []
  for gift in scored[:10]: 
    gift_item = GiftItem(
      id = gift['id'],
      name = gift['name'],
      description = gift['description'],
      price = gift['price'],
      image_url=gift.get("image_url")
    )
    top_gifts.append(gift_item)

  #4 save to state
  state.recommendations = top_gifts
  return state

#6) recommend_ai_gifts_node
recommend_parser = PydanticOutputParser(pydantic_object=GiftItemList)
recommend_prompt = PromptTemplate.from_template(get_template("en", "gift_recommendation_template")) #todo - get locale?

def recommend_ai_gifts_node(state: GiftState):
  # 1) Prepare the inputs for the prompt
  llm_input = populate_answers(state)

  print("recommend ai gift node: llm inputs: ", llm_input)

  # 2) Build the LCEL chain
  chain = (
    {
      "gifter_name": lambda _: llm_input["gifter_name"],
      "gifter_gender": lambda _: llm_input["gifter_gender"],
      "gifter_age": lambda _: llm_input["gifter_age"],
      "your_culture": lambda _: llm_input["your_culture"],
      "which_gifts_enjoy_giving": lambda _: llm_input["which_gifts_enjoy_giving"],
      "occasion": lambda _: llm_input["occasion"],
      "budget": lambda _: llm_input["budget"],
      "receiver_name": lambda _: llm_input["receiver_name"],
      "receiver_gender": lambda _: llm_input["receiver_gender"],
      "relationship": lambda _: llm_input["budget"],
      "date_of_birth": lambda _: llm_input["date_of_birth"],
      "free_weekend_activities": lambda _: llm_input["free_weekend_activities"],
      "passions": lambda _: llm_input["passions"],
      "gift_type_recipient_love": lambda _: llm_input["gift_type_recipient_love"],
      "dietary_cultural_limitations": lambda _: llm_input["dietary_cultural_limitations"],
      "gifts_to_avoid": lambda _: llm_input["gifts_to_avoid"],
    }
    | recommend_prompt
    | llm
    | recommend_parser
  )
  # 3) Invoke the chain; this returns a GiftRecommendationList instance
  result: GiftItemList = chain.invoke({})

  recommendations: List[GiftItem] = result.root

  # 4) Unwrap the list of recommendations
  state.recommendations = recommendations

  return state