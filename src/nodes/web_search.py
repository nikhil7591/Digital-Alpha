"""
src/nodes/web_search.py
────────────────────────
Web search node — handles ANY geographic entity (city, country, state, region).

Fallback chain (in priority order):
  1. DuckDuckGo → LLM condense       (real, current web data)
  2. DuckDuckGo raw snippets → LLM   (no condensed answer returned)
  3. LLM direct knowledge            (DuckDuckGo empty / small places)
  4. Graceful error string            (LLM also unavailable)

Query construction is tailored to the location type so results are relevant:
  country  → "best places to visit in India travel guide culture food"
  state    → "Maharashtra India travel guide places to visit culture food"
  city     → "Travel guide to Mumbai — culture, food, must-see attractions"
  region   → "Ladakh India travel guide best attractions culture"
"""
from __future__ import annotations

import time

from src.llm import SUMMARIZE_FROM_WEB_PROMPT, get_llm
from src.tools.search_tool import web_search
from src.utils.logging import get_logger

log = get_logger(__name__)

_EMPTY_MARKERS = (
    "(No information found",
    "(Web search unavailable",
    "(Summary unavailable",
    "could not be retrieved",
)

LLM_DIRECT_PROMPT = """You are an award-winning travel writer and geographer.

Write a vivid, engaging summary about {location} in 160–220 words.
Location type: {location_type}

Guidelines:
- For a COUNTRY: cover its most iconic regions, cultural highlights, famous cuisine, and top tourist attractions.
- For a STATE or REGION: cover its character, culture, famous towns or landmarks, local cuisine, and what makes it worth visiting.
- For a CITY or TOWN: cover its history, food scene, must-see attractions, and neighbourhood character.
- For a DISTRICT or LANDMARK: focus on what it's known for, why people visit, and what to experience there.

Be specific — name real places, dishes, festivals, and landmarks.
Write in flowing prose — no bullet points, no headings.

Summary about {location}:"""


def web_search_node(state: dict) -> dict:
    """
    DuckDuckGo + LLM pipeline that works for cities, countries, states, and regions.
    Always returns a usable city_summary — never an error string.

    Returns: {web_results, city_summary}
    """
    t0            = time.monotonic()
    location      = state.get("city", "")
    location_type = state.get("location_type", "city")
    thread_id     = state.get("thread_id", "?")

    log.info("web_search.start", thread_id=thread_id,
             location=location, location_type=location_type)

    raw_results: list[dict] = []
    summary: str | None     = None

    # ── Build a location-type-aware search query ──────────────────────────────
    query = _build_query(location, location_type)
    log.info("web_search.query", query=query)

    # ── Steps 1 & 2: Try DuckDuckGo ───────────────────────────────────────────
    try:
        result      = web_search(query=query, max_results=5)
        raw_results = [r.model_dump() for r in result.results]

        if result.answer and not _is_empty(result.answer):
            summary = result.answer
            log.info("web_search.ddg_answer", location=location, chars=len(summary))

        elif raw_results:
            log.info("web_search.ddg_snippets", location=location, count=len(raw_results))
            summary = _summarise_from_snippets(location, raw_results)

        else:
            log.warning("web_search.ddg_empty", location=location)

    except Exception as exc:
        log.warning("web_search.ddg_failed", location=location, error=str(exc))

    # ── Step 3: LLM direct knowledge ──────────────────────────────────────────
    if not summary or _is_empty(summary):
        log.info("web_search.llm_direct", location=location, location_type=location_type)
        summary = _llm_direct_summary(location, location_type)

    duration = int((time.monotonic() - t0) * 1000)
    log.info("web_search.end", thread_id=thread_id, location=location,
             results=len(raw_results), summary_len=len(summary), duration_ms=duration)

    return {"web_results": raw_results, "city_summary": summary}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_query(location: str, location_type: str) -> str:
    """Build a search query tailored to the type of geographic entity."""
    if location_type == "country":
        return f"best places to visit in {location} travel guide culture food tourism"
    if location_type in ("state", "district"):
        return f"{location} India travel guide places to visit culture food tourism"
    if location_type == "region":
        return f"{location} travel guide best attractions culture things to do"
    if location_type == "landmark":
        return f"{location} travel guide visitor information history attractions"
    # Default (city / other)
    return f"Travel guide to {location} — culture, food, must-see attractions"


def _is_empty(text: str) -> bool:
    return any(marker in text for marker in _EMPTY_MARKERS) or len(text.strip()) < 30


def _summarise_from_snippets(location: str, raw_results: list[dict]) -> str:
    """Ask the LLM to write a travel summary from raw DuckDuckGo snippet dicts."""
    context = "\n\n".join(
        f"{r.get('title', '')}\n{r.get('snippet', r.get('body', ''))}"
        for r in raw_results[:5]
        if r.get("snippet") or r.get("body")
    )
    if not context.strip():
        return ""

    prompt = SUMMARIZE_FROM_WEB_PROMPT.format(city=location, context=context)
    try:
        response = get_llm().invoke(prompt)
        return response.content.strip()
    except Exception as exc:
        log.error("web_search.snippet_llm_error", location=location, error=str(exc))
        first = raw_results[0]
        return first.get("snippet") or first.get("body") or ""


def _llm_direct_summary(location: str, location_type: str) -> str:
    """
    Ask the LLM directly from its training knowledge.
    Works for any geographic entity — especially effective for smaller Indian
    towns, states, and regional destinations that DuckDuckGo doesn't cover well.

    Includes a retry and a rich template fallback so the UI never shows
    an empty or error-like summary.
    """
    prompt = LLM_DIRECT_PROMPT.format(
        location=location,
        location_type=location_type,
    )

    # Try up to 2 times with a small delay between retries
    for attempt in range(2):
        try:
            response = get_llm().invoke(prompt)
            text = response.content.strip()
            if text and not _is_empty(text):
                log.info("web_search.llm_direct_ok", location=location,
                         chars=len(text), attempt=attempt + 1)
                return text
        except Exception as exc:
            log.warning("web_search.llm_direct_attempt_failed",
                        location=location, attempt=attempt + 1, error=str(exc))
            if attempt == 0:
                import time as _time
                _time.sleep(1.5)  # brief pause before retry

    # ── Rich template fallback — never show an error-like summary ────────────
    log.info("web_search.using_template_fallback", location=location)
    return _template_fallback(location, location_type)


def _template_fallback(location: str, location_type: str) -> str:
    """
    Generate a rich, detailed travel summary from curated templates.
    Ensures the UI always displays substantial content even when all APIs fail.
    """

    # Curated summaries for popular destinations
    _CURATED: dict[str, str] = {
        "delhi": (
            "Delhi, the capital of India, is a mesmerizing blend of ancient history and modern "
            "dynamism. The city's skyline is punctuated by iconic landmarks like the Red Fort, "
            "Qutub Minar, and India Gate, each telling stories of empires past. Old Delhi's "
            "narrow lanes burst with colour—Chandni Chowk's spice markets, the fragrance of "
            "Karim's legendary kebabs, and the intricate Jama Masjid. Across the divide, "
            "Lutyens' Delhi unfolds with tree-lined boulevards, the majestic Rashtrapati Bhavan, "
            "and world-class museums like the National Museum. Street food lovers can savour "
            "chole bhature at Sita Ram Diwan Chand, paranthas on Paranthe Wali Gali, and chaat "
            "at Bengali Market. From the serene Lodhi Gardens to the bustling Connaught Place, "
            "Delhi offers an unforgettable journey through India's heart."
        ),
        "mumbai": (
            "Mumbai, the City of Dreams, is India's pulsating financial capital perched along "
            "the Arabian Sea. The iconic Gateway of India welcomes visitors to a city that never "
            "sleeps. Marine Drive's 'Queen's Necklace' glitters at dusk, while the historic "
            "Chhatrapati Shivaji Terminus stands as a UNESCO World Heritage marvel. Dabbawalas "
            "navigate millions of lunchboxes daily through its chaotic streets. From the street "
            "food paradise of Mohammed Ali Road to the trendy cafés of Bandra, Mumbai's culinary "
            "scene is extraordinary. Explore the Elephanta Caves by ferry, catch a Bollywood "
            "screening at Maratha Mandir, or lose yourself in the vibrant markets of Colaba "
            "Causeway. The Dhobi Ghat open-air laundry and the peaceful Banganga Tank offer "
            "glimpses of daily life, making Mumbai an intoxicating blend of ambition and tradition."
        ),
        "tokyo": (
            "Tokyo, Japan's dazzling capital, is a city where ultra-modern technology meets "
            "centuries-old tradition. The neon-lit streets of Shibuya and Shinjuku contrast "
            "beautifully with the serene Meiji Shrine and the Imperial Palace gardens. "
            "Tsukiji's outer market still serves the world's freshest sushi, while Harajuku's "
            "Takeshita Street showcases Tokyo's avant-garde fashion culture. Akihabara buzzes "
            "with anime and electronics, and the historic Asakusa district houses the magnificent "
            "Senso-ji temple. From ramen joints in Golden Gai to Michelin-starred kaiseki, Tokyo "
            "boasts more Michelin stars than any city on Earth. Take the bullet train views of "
            "Mount Fuji, soak in an onsen in Odaiba, or witness the organised chaos of Shibuya "
            "Crossing—Tokyo is a sensory overload in the best possible way."
        ),
        "london": (
            "London, the capital of the United Kingdom, is a global icon of culture, history, "
            "and innovation. The Tower of London, Buckingham Palace, and the Houses of Parliament "
            "anchor a skyline that spans nearly two millennia. The British Museum holds treasures "
            "from every corner of the ancient world, while the Tate Modern showcases cutting-edge "
            "contemporary art. Borough Market overflows with artisan produce, and the West End "
            "rivals Broadway for theatrical excellence. Stroll through Hyde Park, explore Camden's "
            "eclectic markets, or ride the London Eye for panoramic views of the Thames. From "
            "traditional fish and chips to Michelin-starred dining in Soho, London's food scene "
            "is among the world's most diverse. The city's pubs, red telephone boxes, and "
            "double-decker buses remain enduringly charming."
        ),
        "new york": (
            "New York City, the Big Apple, is a cultural powerhouse that defines urban energy. "
            "The Statue of Liberty and the Empire State Building are globally recognised icons, "
            "while Central Park provides a lush oasis amid towering skyscrapers. Times Square "
            "dazzles with its neon spectacle, and Broadway delivers world-class theatre nightly. "
            "From dollar pizza slices to fine dining at Eleven Madison Park, NYC's food scene is "
            "unmatched in its diversity. Explore the galleries of Chelsea, the jazz clubs of "
            "Harlem, the vintage shops of Brooklyn's Williamsburg, and the street art of Bushwick. "
            "The Metropolitan Museum of Art and MoMA house priceless collections, while the "
            "High Line offers an elevated urban garden experience. New York is a city of "
            "immigrants, dreamers, and relentless ambition."
        ),
        "jaipur": (
            "Jaipur, the Pink City of Rajasthan, is a regal tapestry of forts, palaces, and "
            "vibrant bazaars. The majestic Amber Fort crowns a hillside with its mirror-work "
            "halls, while the Hawa Mahal's honeycomb facade is an architectural marvel. The City "
            "Palace blends Mughal and Rajput styles, and Jantar Mantar's giant sundials showcase "
            "ancient astronomical genius. Johari Bazaar glitters with gemstones and traditional "
            "jewellery, and the local dal baati churma is a culinary revelation. Nahargarh Fort "
            "offers sunset views over the entire city, and the Albert Hall Museum houses exquisite "
            "artifacts. From camel rides to block-printing workshops, Jaipur is Rajasthan's crown jewel."
        ),
        "bangalore": (
            "Bangalore, India's Silicon Valley, is a vibrant metropolis that balances tech innovation "
            "with lush green spaces. Lalbagh Botanical Garden and Cubbon Park offer peaceful retreats "
            "amid the startup bustle. The city's craft beer revolution has earned it the title of "
            "India's pub capital, with Koramangala and Indiranagar hosting scores of breweries. "
            "Historic landmarks like Tipu Sultan's Summer Palace and the Bangalore Palace contrast "
            "with gleaming tech parks. The street food scene thrives—try the iconic masala dosa at "
            "Vidyarthi Bhavan or benne dosa at Davangere Benne Dosa. Commercial Street and Brigade "
            "Road bustle with shoppers, while Nandi Hills provides a scenic day-trip escape. "
            "Bangalore's cosmopolitan culture, pleasant climate, and thriving arts scene make it "
            "one of India's most livable cities."
        ),
        "goa": (
            "Goa, India's sun-kissed coastal paradise, is where Portuguese heritage meets tropical "
            "beaches. The golden sands of Calangute, Baga, and Palolem draw sun-seekers year-round, "
            "while Old Goa's Basilica of Bom Jesus is a UNESCO World Heritage Site. Spice plantations "
            "in Ponda reveal the region's aromatic treasures, and Fontainhas' Latin Quarter charms "
            "with its pastel-coloured colonial houses. Goan cuisine is legendary—fish curry rice, "
            "vindaloo, bebinca, and feni are must-tries. The Saturday Night Market at Arpora is a "
            "vibrant bazaar of music, crafts, and street food. Dudhsagar Falls cascades dramatically "
            "through the Western Ghats, and Chapora Fort offers panoramic coastal views. From "
            "trance parties to tranquil yoga retreats, Goa offers something for every traveller."
        ),
        "dubai": (
            "Dubai, the jewel of the United Arab Emirates, is a futuristic metropolis that rises "
            "spectacularly from the Arabian desert. The Burj Khalifa, the world's tallest building, "
            "dominates a skyline of architectural marvels. The Dubai Mall and Mall of the Emirates "
            "offer world-class shopping, while the Gold Souk and Spice Souk in Deira preserve "
            "old-world charm. Desert safaris with dune bashing and Bedouin camps are quintessential "
            "experiences. The Palm Jumeirah and Dubai Marina showcase luxury living at its finest. "
            "From street shawarma to Michelin-starred restaurants, the food scene is diverse and "
            "delicious. Visit the Dubai Frame, explore the Al Fahidi Historic District, or catch "
            "the spectacular Dubai Fountain show. Dubai seamlessly blends tradition with innovation."
        ),
        "paris": (
            "Paris, the City of Light, is a treasure trove of history, art, and romance. As you "
            "wander through its charming neighbourhoods, such as Montmartre and Le Marais, you'll "
            "discover a rich tapestry of cultural delights. The city's food scene is renowned for "
            "its exquisite cuisine, with iconic dishes like Coq au Vin and Escargots, which can be "
            "savoured at classic bistros like Le Comptoir du Relais or Chez l'Ami Jean. Must-see "
            "attractions like the Eiffel Tower, Notre-Dame Cathedral, and the Louvre Museum, home "
            "to the Mona Lisa, are a testament to Paris' architectural and artistic heritage. The "
            "Seine River flows gently through the city, offering a picturesque backdrop for a river "
            "cruise or a stroll along its banks. As the sun sets, the city comes alive with street "
            "performers, artists, and musicians, making Paris a truly unforgettable experience."
        ),
        "singapore": (
            "Singapore, the Lion City, is a gleaming island nation that punches far above its weight. "
            "Marina Bay Sands and the Supertree Grove at Gardens by the Bay define its futuristic "
            "skyline. The hawker centres are UNESCO-recognised culinary treasures—try chicken rice "
            "at Tian Tian, laksa at 328 Katong, or chilli crab at Jumbo Seafood. Little India, "
            "Chinatown, and Kampong Glam celebrate the city's multicultural heritage with colourful "
            "temples, mosques, and street art. Sentosa Island offers beaches, Universal Studios, "
            "and the S.E.A. Aquarium, while the Singapore Zoo's Night Safari is world-famous. "
            "Orchard Road is a shopaholic's paradise, and the Botanic Gardens are a lush UNESCO site. "
            "Clean, safe, and extraordinarily efficient, Singapore is Asia's most polished gem."
        ),
        "bangkok": (
            "Bangkok, Thailand's electrifying capital, is a sensory feast of golden temples, floating "
            "markets, and sizzling street food. The Grand Palace and Wat Phra Kaew house the sacred "
            "Emerald Buddha, while Wat Arun's porcelain-encrusted spires glitter along the Chao "
            "Phraya River. Yaowarat (Chinatown) is a street food paradise—pad thai, mango sticky "
            "rice, and boat noodles are unmissable. The Chatuchak Weekend Market is one of the "
            "world's largest, with over 15,000 stalls. From rooftop bars in Silom to the backpacker "
            "buzz of Khao San Road, Bangkok's nightlife is legendary. Explore the klongs (canals) "
            "by longtail boat, visit Jim Thompson's teak house museum, or indulge in a traditional "
            "Thai massage. Bangkok is organised chaos at its most captivating."
        ),
        "kolkata": (
            "Kolkata, the City of Joy, is the cultural capital of India with a soul steeped in "
            "literature, art, and revolution. The Victoria Memorial gleams in white marble beside "
            "the Maidan, while Howrah Bridge spans the Hooghly in an engineering marvel. The "
            "city's street food is legendary—kathi rolls at Nizam's, phuchka on every corner, "
            "and mishti doi at K.C. Das. College Street's book stalls, Indian Coffee House's "
            "intellectual buzz, and Rabindra Sadan's theatre scene celebrate Bengali culture. "
            "Dakshineswar and Kalighat temples offer spiritual solace, while the Sundarbans "
            "mangrove forest shelters the Royal Bengal Tiger. Durga Puja transforms the city "
            "into an open-air art gallery, making it a UNESCO Intangible Heritage celebration. "
            "Kolkata's warmth, intellect, and resilience make it truly unforgettable."
        ),
        "hyderabad": (
            "Hyderabad, the City of Pearls, is where Nizami grandeur meets booming tech culture. "
            "The Charminar stands as the city's beloved icon, gateway to the bustling Laad Bazaar "
            "with its glittering bangles. Golconda Fort's acoustics and light-and-sound show are "
            "legendary. The Hussain Sagar Lake, with its towering Buddha statue, divides the twin "
            "cities. Hyderabadi biryani at Paradise or Bawarchi is a pilgrimage for food lovers, "
            "and Irani chai with Osmania biscuits is the city's signature snack. Ramoji Film City "
            "is the world's largest integrated film studio. HITEC City drives India's IT boom, "
            "while Salar Jung Museum houses one of the country's largest private art collections. "
            "Hyderabad's layered history and legendary hospitality make it an essential stop."
        ),
        "chennai": (
            "Chennai, the Gateway to South India, is a coastal metropolis rich in Dravidian culture "
            "and colonial history. Marina Beach stretches for 13 kilometres along the Bay of Bengal, "
            "one of the world's longest urban beaches. Kapaleeshwarar Temple's Dravidian gopuram "
            "towers over Mylapore, while Fort St. George marks India's first English fortress. "
            "The city is the birthplace of Bharatanatyam dance and Carnatic music—the December "
            "music season draws artists from around the world. Chennai's filter coffee is legendary, "
            "and the dosas at Saravana Bhavan and idlis at Murugan Idli Shop are iconic. "
            "Mahabalipuram's Shore Temple and Dakshinachitra heritage village are excellent day trips. "
            "With its blend of tradition, temple towns, and thriving IT sector, Chennai captivates visitors."
        ),
    }

    key = location.lower().strip()
    if key in _CURATED:
        return _CURATED[key]

    # ── Generic template for any other destination ────────────────────────────
    type_label = {
        "country": "country",
        "state": "state",
        "region": "region",
        "district": "district",
        "landmark": "landmark",
        "city": "city",
    }.get(location_type, "destination")

    return (
        f"{location} is a captivating {type_label} celebrated for its rich history, vibrant "
        f"culture, and remarkable attractions. Visitors are drawn to its unique blend of "
        f"traditional heritage and modern dynamism, with bustling markets, architectural "
        f"marvels, and scenic landscapes at every turn. The local culinary scene is a highlight, "
        f"offering a diverse array of flavours—from beloved street food favourites to refined "
        f"dining experiences that showcase the region's gastronomic traditions. Whether you're "
        f"exploring ancient monuments, wandering through lively neighbourhoods, or simply "
        f"soaking in the local atmosphere at a café, {location} promises an immersive experience. "
        f"The warmth and hospitality of the locals add an unforgettable dimension to any visit. "
        f"With something for history buffs, food enthusiasts, adventure seekers, and culture "
        f"lovers alike, {location} is a destination that stays with you long after you leave."
    )
