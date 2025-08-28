import os
from sentence_transformers import SentenceTransformer, util
import torch
from typing import TypedDict, Annotated, List, Dict
from langgraph.graph import StateGraph, END

# -- 1. Define Persona personas ---
PERSONA_personaS = {
    "dreamer": "Embodies true romance, cherishing meaningful moments and sentimental gestures over extravagance. A handpicked bouquet or thoughtful gesture speaks louder than any flashy gift. Romance is a way of life. They cherish the magic of an intimate dinner for two. They’ve likely saved any note you’ve written, keeping it safe to cherish later.",
    "glamourista": "Embodies sophistication, thriving on elegance, exclusivity, and indulgence. For them, luxury is a way of life. Lives for high-end fashion, lavish experiences, and all things opulent. Captivated by anything that sparkles or shines. Prioritizes quality and exclusivity over affordability.",
    "spark": "Radiates joy, thrives on spontaneity, and loves creating laughter-filled memories. They are the ultimate Fun-Seeker, always chasing excitement. Their energy is contagious, and they thrive in lively, fun-filled settings. Every day is an opportunity for new adventures and lasting memories. They’re drawn to the unexpected and delight in playful, unconventional ideas.",
    "traditionalist": "Grounded in tradition and timeless values, your partner treasures meaningful moments with loved ones. Simplicity and thoughtfulness are their love language. Family gatherings, heirlooms, and traditions hold a special place in their heart. They find beauty in the understated and appreciate the charm of timeless things. For them, it’s the thought and story behind the gift that truly matters.",
    "explorer": "Fearless and curious, your partner thrives on adventure and the thrill of discovery. They seek experiences that spark excitement and create lasting memories. They embrace the thrill of unpredictability and the excitement of new experiences. From hidden trails to bustling cities, they always have a backpack ready. For them, stories and memories are worth more than material possessions.",
    "zenith": "Relaxation is sacred, and self-care is a way of life. They find peace and joy in creating calm, soothing environments that nourish the mind and body. They prioritize self-care and understand the importance of balance. From aromatherapy to spa days, they know how to unwind in style. They cherish the small indulgences that bring peace to their world.",
    "guardian": "Compassionate and principled, They are dedicated to making a positive impact on the world through social causes and ethical choices. They dedicate themselves to creating a better world. They make thoughtful choices that align with their principles. Acts of service and generosity fuel their soul.",
    "intellectual": "They thrive on mental stimulation, deep learning, and meaningful connections. Intellectual growth brings them joy. Loves new knowledge, whether through books, discussions, or experiences. Small talk isn’t their thing—they prefer meaningful conversations. From puzzles to workshops, they’re always expanding their horizons.",
}

class PersonaClassifier:
    """
    Handles persona classification using sentence embeddings and cosine similarity.
    """
    def __init__(self, model_name='all-MiniLM-L6-v2'):
        """
        Initializes the classifer and pre-computes person embeddings.

        Args:
            model_name (str): The name of the sentence-transformer model to use.
        """
        print("Initializing SentenceTransformer model..")
        #Use a GPU if available, otherwise fallback to cpu
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = SentenceTransformer(model_name, device=self.device)
        self.persona_names = list(PERSONA_personaS.keys())
        self.persona_descriptions = list(PERSONA_personaS.values())

        print("Computing embeddings for persona personas")
        #Compute embeddings for the persona descriptions once and store them
        self.persona_embeddings = self.model.encode(self.persona_descriptions, convert_to_tensor=True, device=self.device)
        print("Classifier initialized successfully")

    def classify(self, user_inputs: List[str]) -> List[Dict[str, any]]:
        """
         Classifies a list of user input strings and returns the top 2 matching
        persona personas with their similarity scores.
        
        Args:
            user_input (str): The user's text (e.g., their interests or gift request).
        Returns:
            List[Dict[str, any]]: A list of dictionaries, each containing the 'name' of the
                                    persona and its 'score' (0.0 to 1.0).
        """
        if not user_inputs:
            return []
        
        # Combine user input strings
        combined_input = ". ".join(user_inputs)

        # 1. Encode the combined user's input to get its embedding
        input_embedding = self.model.encode(combined_input, convert_to_tensor=True, device=self.device)

        # 2. Compute cosine similarity between the input and all the persona embeddings
        cosine_scores = util.cos_sim(input_embedding, self.persona_embeddings)

        # 3. Find the top 2 personas match
        top_k_results = torch.topk(cosine_scores, k=2)

        # 4. Get the names of the top 2 personas
        top_personas = [self.persona_names[i] for i in top_k_results.indices[0]]

        return top_personas

# Instantiate the classifier.
classifier = PersonaClassifier() #todo check instantiation is only once

def classify_personas(user_inputs: List[str]) -> List[str]:
    """
    This is the node helper that performs classification

    Args:
        user_inputs (List[str]): combined user texts List array
    
    Returns:
        List[str]: Top k personas
    """
    
    print(f"Executing classification... {user_inputs}")
    classified_personas = classifier.classify(user_inputs)
    print(f"Classification Result: {classified_personas}")

    return classified_personas