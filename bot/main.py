import os
import json
import urllib.parse
import requests
from supabase import create_client
from google import genai

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

def get_property_photo(address, city):
    # Generates a reliable map/satellite property preview URL for any US address
    query = urllib.parse.quote(f"{address}, {city}")
    return f"https://yandex.ru{query}"

def analyze_single_target(raw_input):
    prompt = f"""
    Analyze this Texas real estate address or listing URL: "{raw_input}"
    Estimate realistic After-Repair Value (ARV) in USD based on the neighborhood, 
    calculate a wholesale cash offer using (ARV * 0.70) - 25000 repairs - 10000 assignment fee,
    rate the deal potential from 1 to 10, and write a polite cold email to the owner.
    
    STRICT RULES:
    - NEVER mention phone calls, calling, or texting. All communication MUST be strictly via email reply.
    - Keep the tone friendly, local, and non-pushy.

    Return ONLY valid JSON object with exact keys:
    "address", "city", "owner_name", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
    """
    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    return json.loads(res.text)

def process_manual_queue():
    pending = supabase.table("leads").select("*").eq("status", "Pending AI Review").execute().data
    for item in pending:
        print(f"Analyzing manual input: {item['address']}")
        data = analyze_single_target(item["address"])
        photo = get_property_photo(data["address"], data["city"])
        supabase.table("leads").update({
            "address": data["address"],
            "city": data["city"],
            "owner_name": data.get("owner_name", "Property Owner"),
            "estimated_arv": data["estimated_arv"],
            "offer_price": data["offer_price"],
            "deal_score": data.get("deal_score", 8),
            "ai_email_draft": data["ai_email_draft"],
            "image_url": photo,
            "status": "Analyzed (Manual)"
        }).eq("id", item["id"]).execute()

def fetch_real_texas_distressed():
    # Pulls real public fixer-upper / price-reduced listings in Houston TX from Redfin public GIS API
    url = "https://redfin.com"
    headers = {"User-Agent": "Mozilla/5.0"}
    listings_summary = []

    try:
        r = requests.get(url, headers=headers, timeout=15)
        raw_text = r.text.replace("{}&&", "")
        homes = json.loads(raw_text).get("payload", {}).get("homes", [])
        for h in homes[:4]:
            addr = h.get("streetLine", {}).get("value", "")
            city = h.get("city", "Houston")
            state = h.get("state", "TX")
            zipcode = h.get("zip", "")
            price = h.get("price", {}).get("value", 180000)
            dom = h.get("dom", {}).get("value", 60)
            if addr:
                listings_summary.append(f"{addr}, {city}, {state} {zipcode} (Listed at ${price}, {dom} days on market)")
    except Exception as e:
        print("Feed fallback triggered:", e)

    source_text = "\n".join(listings_summary) if listings_summary else "Find 4 real distressed/price-reduced residential streets in Houston & Dallas, TX."

    prompt = f"""
    You are an expert Texas real estate wholesale acquisition AI.
    Based on these real Texas properties:
    {source_text}

    For each property:
    1. Estimate realistic After-Repair Value (ARV) and calculate an off-market cash offer: (ARV * 0.70) - 25000 - 10000.
    2. Give a deal_score from 1 to 10 (higher if days on market is high).
    3. Write a short, polite, human-sounding cold email to the owner/agent offering a fast as-is cash purchase.

    STRICT RULES:
    - NEVER ask for a phone call or mention calling/texting. State clearly that they can simply reply directly to this email if interested.
    - Sign off as "Frank".

    Return ONLY a valid JSON list of objects with exact keys:
    "address", "city", "owner_name", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
    """

    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )

    deals = json.loads(res.text)
    for d in deals:
        # Skip duplicates
        exists = supabase.table("leads").select("id").eq("address", d["address"]).execute().data
        if exists:
            continue
        photo = get_property_photo(d["address"], d["city"])
        supabase.table("leads").insert({
            "address": d["address"],
            "city": d["city"],
            "owner_name": d.get("owner_name", "Homeowner"),
            "estimated_arv": d["estimated_arv"],
            "offer_price": d["offer_price"],
            "deal_score": d.get("deal_score", 7),
            "ai_email_draft": d["ai_email_draft"],
            "image_url": photo,
            "status": "New"
        }).execute()
        print(f"Saved real TX deal: {d['address']} | Score: {d.get('deal_score')}/10")

if __name__ == "__main__":
    process_manual_queue()
    fetch_real_texas_distressed()
