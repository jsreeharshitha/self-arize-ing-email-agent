from mcp.server.fastmcp import FastMCP
from db.mongo_client import get_collection
from config import settings
from datetime import datetime, timezone
import json
from bson import ObjectId
from tools.embedding_tool import generate_embedding

# Initialize FastMCP for MongoDB Preference Management
mcp = FastMCP("PreferenceManager")

@mcp.tool()
def update_user_preference(user_id: str, message_id: str, sender_domain: str, llm_semantic_note: str, preferred_action: str = "none", confidence_score: float = 0.5) -> str:
    """
    Updates or inserts a user preference record in MongoDB.
    Uses message_id for uniqueness to ensure distinct memories per email interaction.
    """
    try:
        collection = get_collection(settings.PREFERENCES_COLLECTION)
        
        # Generate embedding for the semantic note to enable vector search
        embedding = generate_embedding(llm_semantic_note)
        
        pref_doc = {
            "user_id": user_id,
            "message_id": message_id,
            "sender_domain": sender_domain,
            "structured_rule": {
                "preferred_action": preferred_action
            },
            "llm_semantic_note": llm_semantic_note,
            "vector_embedding": embedding,
            "confidence_score": confidence_score,
            "last_updated": datetime.now(timezone.utc).isoformat()
        }
        
        # Use user_id and message_id as a unique key for upsert
        result = collection.update_one(
            {"user_id": user_id, "message_id": message_id},
            {"$set": pref_doc},
            upsert=True
        )
        
        status = "Updated" if result.matched_count > 0 else "Inserted"
        return f"Successfully {status} preference for {sender_domain} (Msg: {message_id})"
    except Exception as e:
        return f"Error updating preference: {str(e)}"

@mcp.tool()
def get_user_preferences(user_id: str) -> str:
    """
    Retrieves all stored preferences for a specific user.
    """
    try:
        collection = get_collection(settings.PREFERENCES_COLLECTION)
        prefs = list(collection.find({"user_id": user_id}))
        
        # Remove ObjectId for JSON serialization
        for p in prefs:
            p["_id"] = str(p["_id"])
            
        return json.dumps(prefs, indent=2)
    except Exception as e:
        return f"Error fetching preferences: {str(e)}"
