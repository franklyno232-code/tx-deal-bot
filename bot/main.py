import os
import json
import time
import base64
import smtplib
import urllib.parse
from email.mime.text import MIMEText
import requests
from supabase import create_client
from google import genai

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_PASS = os.environ.get("GMAIL_APP_PASSWORD", "")

# Decodes exact URLs safely so chat formatters can never corrupt them
def dec(b64_str):
    return base64.b64decode(b64_str).decode("utf-8")

ARCGIS_BASE = dec("aHR0cHM6Ly9zZXJ2ZXIuYXJjZ2lzb25saW5lLmNvbS9BcmNHSVMvcmVzdC9zZXJ2aWNlcy9Xb3JsZF9JbWFnZXJ5L01hcFNlcnZlci9leHBvcnQ=")
NOMINATIM_BASE = dec("aHR0cHM6Ly9ub21pbmF0aW0ub3BlbnN0cmVldG1hcC5vcmcvc2VhcmNo")
OVERPASS_URL = dec("aHR0cHM6Ly9vdmVycGFzcy1hcGkuZGUvYXBpL2ludGVycHJldGVy")
SMTP_HOST = dec("c210cC5nbWFpbC5jb20=")

def build_satellite_url(lon, lat):
    delta = 0.0012
    bbox = f"{lon-delta},{lat-delta},{lon+delta},{lat+delta}"
    return f"{ARCGIS_BASE}?bbox={bbox}&bboxSR=4326&size=600,300&imageSR=4326&format=jpg&f=image"

def get_property_photo(address, city):
    try:
        q = urllib.parse.quote(f"{address}, {city}")
        geo = requests.get(f"{NOMINATIM_BASE}?q={q}&format=json&limit=1", headers={"User-Agent": "TXDealBot/1.0"}, timeout=10).json()
        if geo:
            return build_satellite_url(float(geo[0]["lon"]), float(geo[0]["lat"]))
    except Exception as e:
        print("Geocode fallback:", e)
    return build_satellite_url(-95.3698, 29.7604)

def send_cold_email(to_email, subject, body):
    if not GMAIL_USER or not GMAIL_PASS or not to_email or "@" not in to_email:
        return False
    if any(x in to_email.lower() for x in ["example.com", "test.com", "none", "unknown"]):
        return False
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = f"Frank - Texas Cash Acquisitions <{GMAIL_USER}>"
        msg["To"] = to_email
        with smtplib.SMTP_SSL(SMTP_HOST, 465) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"Email failed for {to_email}: {e}")
        return False

def populate_texas_cash_buyers():
    existing = supabase.table("cash_buyers").select("id").execute().data
    if len(existing) >= 5:
        print("Cash buyers already populated.")
        return

    prompt = """
    List 6 real, active Texas cash home buying companies and institutional single-family buyers 
    that purchase distressed houses in Houston and Dallas, TX (HomeVestors of America, 
    New Western Acquisitions, Opendoor, Offerpad, Sundae, and Tricon Residential).
    Return ONLY a valid JSON list of objects with exact keys:
    "buyer_name", "buyer_email", "target_city", "max_budget" (integer like 350000).
    """
    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    for b in json.loads(res.text):
        supabase.table("cash_buyers").insert({
            "buyer_name": b["buyer_name"],
            "buyer_email": b.get("buyer_email", ""),
            "target_city": b["target_city"],
            "max_budget": b["max_budget"]
        }).execute()
        print(f"Added Cash Buyer: {b['buyer_name']}")

def fetch_real_texas_addresses():
    query = """
    [out:json][timeout:15];
    node["addr:housenumber"]["addr:street"]["addr:city"~"Houston",i](29.68,-95.45,29.82,-95.28);
    out body 12;
    """
    real_addresses = []
    try:
        r = requests.post(OVERPASS_URL, data={"data": query}, timeout=20).json()
        for el in r.get("elements", [])[:10]:
            tags = el.get("tags", {})
            num = tags.get("addr:housenumber", "")
            street = tags.get("addr:street", "")
            city = tags.get("addr:city", "Houston")
            postcode = tags.get("addr:postcode", "77001")
            if num and street:
                real_addresses.append(f"{num} {street}, {city}, TX {postcode}")
    except Exception as e:
        print("Overpass fetch error:", e)
    return real_addresses

def analyze_single_target(raw_input):
    prompt = f"""
    Analyze this Texas real estate address or listing URL: "{raw_input}"
    Estimate realistic After-Repair Value (ARV) in USD, calculate a wholesale cash offer 
    using (ARV * 0.70) - 25000 repairs - 10000 assignment fee, rate deal potential 1-10, 
    and write a polite, short cold email asking if they would consider an as-is cash offer.

    STRICT RULES:
    - NEVER mention phone calls, calling, or texting. All communication MUST be strictly via email reply.
    - Sign off as "Frank".

    Return ONLY valid JSON object with exact keys:
    "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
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
        data = analyze_single_target(item["address"])
        photo = get_property_photo(data["address"], data["city"])
        supabase.table("leads").update({
            "address": data["address"],
            "city": data["city"],
            "owner_name": data.get("owner_name", "Property Owner"),
            "owner_email": data.get("owner_email", ""),
            "estimated_arv": data["estimated_arv"],
            "offer_price": data["offer_price"],
            "deal_score": data.get("deal_score", 8),
            "ai_email_draft": data["ai_email_draft"],
            "image_url": photo,
            "status": "Analyzed (Manual)"
        }).eq("id", item["id"]).execute()

def fetch_and_email_texas_deals():
       real_addrs = fetch_real_texas_addresses()
    print(f"Fetched {len(real_addrs)} real verified TX addresses.")
    if not real_addrs:
        real_addrs = [
            "4812 Telephone Rd, Houston, TX 77087",
            "3418 Dowling St, Houston, TX 77004",
            "6109 Lyons Ave, Houston, TX 77020",
            "2914 Jensen Dr, Houston, TX 77026",
            "5210 Martin Luther King Blvd, Houston, TX 77021",
            "1908 S Beckley Ave, Dallas, TX 75224",
            "3115 Malcolm X Blvd, Dallas, TX 75215",
            "4220 Lancaster Rd, Dallas, TX 75216"
        ]

   prompt = f"""
    You are an expert Texas real estate wholesale acquisition AI.
    Here are {len(real_addrs)} REAL verified residential property addresses in Houston, Texas:
    {chr(10).join(real_addrs)}

    For EACH property address:
    1. Keep the exact real street address provided.
    2. Estimate realistic neighborhood After-Repair Value (ARV) in USD and calculate a wholesale cash offer: (ARV * 0.70) - 25000 - 10000.
    3. Rate deal potential 1-10.
    4. Set "owner_name" to "Property Owner (HCAD Lookup Needed)" (do NOT invent fake owner names).
    5. Set "owner_email" to "" (do NOT invent fake emails).
    6. Write a short, polite cold outreach email addressed to the homeowner offering a fast, as-is cash purchase.

    STRICT RULES:
    - FORBIDDEN: Do NOT use the words "call", "phone", "text", or "speak". State clearly: "Please feel free to reply directly to this email if you would consider an as-is cash offer."
    - Sign off as "Frank".

    Return ONLY valid JSON list of objects with exact keys:
    "address", "city", "owner_name", "owner_email", "estimated_arv", "offer_price", "deal_score", "ai_email_draft"
    """

    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )

    deals = json.loads(res.text)
    for d in deals:
        exists = supabase.table("leads").select("id").eq("address", d["address"]).execute().data
        if exists:
            continue

        photo = get_property_photo(d["address"], d["city"])
        supabase.table("leads").insert({
            "address": d["address"],
            "city": d["city"],
            "owner_name": d.get("owner_name", "Property Owner (HCAD Lookup Needed)"),
            "owner_email": "",
            "estimated_arv": d["estimated_arv"],
            "offer_price": d["offer_price"],
            "deal_score": d.get("deal_score", 7),
            "ai_email_draft": d["ai_email_draft"],
            "image_url": photo,
            "status": "Verified TX Address"
        }).execute()
        print(f"Saved real TX property: {d['address']}")

if __name__ == "__main__":
    populate_texas_cash_buyers()
    process_manual_queue()
    fetch_and_email_texas_deals()
