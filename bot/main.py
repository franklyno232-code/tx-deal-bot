import os
import json
from supabase import create_client
from google import genai

# 1. Connect to Supabase & Gemini AI
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

def generate_texas_leads():
    prompt = """
    You are an expert Texas real estate wholesaling AI. 
    Generate 3 realistic off-market distressed property leads in Houston or Dallas, Texas 
    for testing our pipeline. For each property, estimate the After-Repair Value (ARV), 
    calculate a cash offer using (ARV * 0.70) - 25000 repairs - 10000 assignment fee, 
    and write a short, polite, human-sounding cold email to the homeowner asking if they 
    would consider a fast as-is cash offer.

    Return ONLY valid JSON as a list of objects with these exact keys:
    "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "ai_email_draft"
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )

    leads = json.loads(response.text)

    for lead in leads:
        supabase.table("leads").insert({
            "address": lead["address"],
            "city": lead["city"],
            "owner_name": lead["owner_name"],
            "owner_email": lead["owner_email"],
            "estimated_arv": lead["estimated_arv"],
            "offer_price": lead["offer_price"],
            "ai_email_draft": lead["ai_email_draft"],
            "status": "New"
        }).execute()
        print(f"Saved lead: {lead['address']} | Offer: ${lead['offer_price']}")

if __name__ == "__main__":
    generate_texas_leads()
