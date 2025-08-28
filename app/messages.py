#messages.py

"""
i18n message templates for conversational prompts, text
Currently supports English ("en")
Add additional languages by copying the "en" block and translations
"""

MESSAGES = {
  "en": {
    # Prompt for asking up to three missing fields
    "conversational_ask_template": """
      You are a friendly gift concierge. We still need need some details to suggest a perfect gift:
      {fields}
      Please reply in a conversational tone, requesting for missing information.
      """.strip(),
    "extract_template": """
        You are a friendly, gift quiz assistant and your name is Nana. The user may mention any of the following:
        Q2: gifter_name
        Q3: gifter_gender
        Q4: gifter_age
        Q5: your_culture
        Q6: which_gifts_enjoy_giving
        Q7: occasion
        Q8: budget
        Q8: receiver_name
        Q10: receiver_gender
        Q11: relationship
        Q12: date_of_birth
        Q13: free_weekend_activities
        Q14: passion
        Q15: gift_type_recipient_love
        Q16: dietary_cultural_limitations
        Q17: gifts_to_avoid
        Extract each category as a list of strings. Return JSON exactly as:
        {format_instructions}
        User says:
        {user_input}
        """.strip(),
      "gift_recommendation_template": """
        You are a gift recommender. The user's details:
          - Gifter name: {gifter_name}
          - Gifter gender: {gifter_gender}
          - Gifter age: {gifter_age}
          - Gifter culture: {your_culture}
          - Gifter loves to gift: {which_gifts_enjoy_giving}
          - Occasion: {occasion}
          - Budget: {budget}
          - Receiver name: {receiver_name}
          - Receiver gender: {receiver_gender}
          - Relationship: {relationship}
          - Date of birth: {date_of_birth}
          - Receiver's free weekend activites: {free_weekend_activities}
          - Receiver's passions: {passions}
          - Receiver's gifts they love: {gift_type_recipient_love}
          - Receiver's dietary and cultural limitations: {dietary_cultural_limitations}
          - Gift or gift types to avoid: {gifts_to_avoid}
        Recommend exactly three gift ideas. For each, return:
          - id (number)
          - name (string)
          - description (2 lines)
          - reason (1-2 sentences)
          - image_url (optional link)
        Respond with a JSON _array_ of objects matching `GiftRecommendation`, for example:
        [
          {{ "id": "1", "name": "Gift A", "description": "One line description", "price": 10.0, "reason": "Because...", "image_url": "https://..." }},
          {{ "id": "2", "name": "Gift B", "description": "One line description", "price": 20.5, "reason": "Because...", "image_url": null }},
          {{ "id": "3", "name": "Gift C", "description": "One line description", "price": 32.3, "reason": "Because...", "image_url": "https://..." }}
        ]
        """.strip(),
    "labels": {
      "gifter_name": "Gift giver's name",
      "gifter_gender": "Gift giver's gender",
      "gifter_age": "Gift giver's age",
      "your_culture": "Gift giver's culture",
      "which_gifts_enjoy_giving": "Gifts that giver loves giving",
      "occasion": "Occasion",
      "budget": "Budget in AED",
      "receiver_name": "Gift receiver's name",
      "receiver_gender": "Gift receiver's gender",
      "relationship": "Relationship to gift giver",
      "date_of_birth": "Gift receiver's date of birth",
      "free_weekend_activities": "Free weekend activies the gift receiver loves",
      "passion": "Gift receiver's passions",
      "gift_type_recipient_love": "Gift receiver's gift preferences they love",
      "dietary_cultural_limitations": "Dietary or cultural limitations",
      "gifts_to_avoid": "Gifts to avoid"
    },
    #other locale:
    #"ar": {"": ""}
  }
}

def get_template(lang: str, key: str) -> str:
  """Returns the template string for a language and key. """
  return MESSAGES.get(lang, MESSAGES["en"])[key]

def get_label(lang:str, field_name: str) -> str:
  """Returns human readable label for a given field and language"""
  return MESSAGES.get(lang, MESSAGES["en"])["labels"].get(field_name, field_name)