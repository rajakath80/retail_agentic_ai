from typing import List, Dict, Tuple, Any

def compute_persona_scores(answers: Dict[str, Any], keywords: List[Dict[str, Any]]) -> Tuple[Dict[str, float], List[str]]:
  print("In compute persona scores ... ")
  """
  Compute persona scores based on matching keywords in the user's answers.
    
    Args:
        answers: A dict containing at least the first three keys:
            {
              "which_gifts_enjoy_giving": List[str],
              "free_weekend_activities": List[str],
              "passion": List[str],
              "gift_type_recipient_love": List[str],
              "dietary_cultural_limitations": List[str],
              "gifts_to_avoid": List[str]
              # (other keys are ignored here)
            }
        keywords: A list of dicts, each row representing one keyword record from the DB:
            [
              {
                "keyword": <str>,
                "type": <str>,               # (e.g. "interest" / "personality" / "gift_preferences")
                "explorer": <float>,
                "guardian": <float>,
                "intellectual": <float>,
                "glamourista": <float>,
                "zenith": <float>,
                "spark": <float>,
                "dreamer": <float>,
                "traditionalist": <float>
              },
              ...
            ]
    
    Returns:
        scores_dict: A mapping from each persona name to its cumulative score.
        matched_list: A list of keyword strings that matched at least one answer entry.
  """

  #1 extract answers
  free_weekend_activities: List[str] = [s.lower() for s in (answers.get("free_weekend_activities") or [])]
  passion: List[str] = [s.lower() for s in (answers.get("passion") or [])]
  gift_type_recipient_love: List[str] = [s.lower() for s in (answers.get("gift_type_recipient_love") or [])]
  which_gifts_enjoy_giving: List[str] = [s.lower() for s in (answers.get("which_gifts_enjoy_giving") or [])]

  print(free_weekend_activities, passion, gift_type_recipient_love, which_gifts_enjoy_giving)
  #print(keywords)

  

  #2 determine persona column names
  if not keywords:
    return {}, [] 

  sample_row = keywords[0]
  persona_names = [k for k in sample_row.keys() if k not in ("keyword", "type")]

  #3 initialize scores to zero
  scores_dict: Dict[str, float] = {arc: 0.0 for arc in persona_names}
  matched_list: List[str] = []

  #4 for each keyword row, see if it matches any user answer (substring match, lowercase)
  for row in keywords:
    raw_kw = row.get("keyword", "")
    if not isinstance(raw_kw, str):
      continue
    kw =raw_kw.strip().lower()
    if not kw:
      continue
    
    #check if this keyword appears in any three of answers list
    found = False
    gifter_found = False
    for text in free_weekend_activities + passion + gift_type_recipient_love:
      if kw in text:
        found = True
        break
      
    if not found:
      continue

    #5 if matched, record the keyword and add its weight
    matched_list.append(kw)
    for arc in persona_names:
      weight = row.get(arc, 0.0)
      try:
        w = float(weight)
      except (TypeError, ValueError):
        w = 0.0
      scores_dict[arc] += w

  print("returning scored_dict & matched_list: ", scores_dict, matched_list)  

  return scores_dict, matched_list

def compute_gift_score(gift: Dict[str, Any], answers: Dict[str, Any]) -> int:
  """
  Compute a score for a gift based on how well it matches user input
  """

  score = 0

  #match interests (weight = 2 per match)
  score += len(set(gift['interest_tags']) & set(answers['interests'])) * 2

  #match personality traits (weight = 2 per match)
  score += len(set(gift['personality_tags']) & set(answers['personality_traits'])) * 2

  #match gift type preferences (weight = 3 per match)
  score += len(set(gift['preference_tags']) & set(answers['gift_preferences'])) * 3

  #match occasion (exact match, +2 points)
  score += 2 if answers['occasion'] in gift['occasion_tags'] else 0

  #match relationship to recipient (exact match, +2 points)
  score += 2 if answers['relationship'] in gift['relationship_tags'] else 0

  #match cultural lens (weight = 1 per match)
  score += len(set(gift['cultural_tags']) & set(answers['cultural_lens'])) * 1

  return score