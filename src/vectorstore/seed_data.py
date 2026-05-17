"""
src/vectorstore/seed_data.py
─────────────────────────────
Seeds the ChromaDB collection with rich travel content for 3 cities.

Idempotent — safe to re-run: checks document count before inserting.

Run with:
    python -m src.vectorstore.seed_data
"""
from __future__ import annotations

import sys

# ── Seed content ──────────────────────────────────────────────────────────────
# Each city gets ≥ 5 thematic paragraphs (~400 tokens each) so the vector
# similarity search has enough signal to return high-quality chunks.

SEED_DOCUMENTS: list[tuple[str, dict]] = [

    # ── PARIS ──────────────────────────────────────────────────────────────────

    (
        "Paris, the City of Light, is the capital of France and one of the world's most "
        "visited cities. Built along the banks of the River Seine, it is home to over two "
        "million people and draws tens of millions of tourists each year. The city's grand "
        "boulevards, Haussmann-era architecture, and iconic landmarks — the Eiffel Tower, "
        "Notre-Dame Cathedral, and the Arc de Triomphe — have made it a universal symbol of "
        "romance, art, and culture. Founded around 250 BC as a Gallic settlement called "
        "Lutetia, Paris grew into the capital of the Frankish kingdom and later became the "
        "centre of French intellectual and artistic life during the Enlightenment.",
        {"city": "Paris", "section": "history"},
    ),
    (
        "French cuisine reached its pinnacle in Paris. The city is home to more Michelin-starred "
        "restaurants than almost anywhere else on earth, yet its soul lives in the humble "
        "neighbourhood boulangerie. A proper Parisian breakfast means a buttery croissant or "
        "pain au chocolat still warm from the oven. Lunch might be a croque-monsieur at a zinc-topped "
        "café terrace, while dinner calls for classics like duck confit, beef bourguignon, or sole "
        "meunière. The covered Marché d'Aligre and the sprawling Marché des Enfants Rouges "
        "are treasure troves of artisan cheese, charcuterie, and fresh produce. For dessert, a "
        "visit to Pierre Hermé for a salted-caramel macaron is non-negotiable.",
        {"city": "Paris", "section": "food"},
    ),
    (
        "The Louvre Museum, the world's largest art museum, houses over 35,000 works including "
        "Leonardo da Vinci's Mona Lisa and the ancient Greek statue the Venus de Milo. Just across "
        "the Tuileries Garden stands the Musée d'Orsay, the premier destination for Impressionist "
        "and Post-Impressionist art — Monet's water lilies, Renoir's Ball at the Moulin de la "
        "Galette, and Van Gogh's Bedroom in Arles all reside here. The Centre Pompidou offers "
        "cutting-edge contemporary art in a building whose exposed structural skeleton caused "
        "scandal when it opened in 1977. No visit is complete without a stroll through the "
        "Palace of Versailles gardens, a short train ride away.",
        {"city": "Paris", "section": "culture"},
    ),
    (
        "The Eiffel Tower is the most recognisable structure in Paris. Designed by Gustave Eiffel "
        "for the 1889 World's Fair, it stands 330 metres tall and was the world's tallest man-made "
        "structure for 41 years. The three observation levels offer panoramic views across the "
        "city; at night, 20,000 light bulbs create a sparkling display every hour on the hour. "
        "Nearby, the Champ de Mars park is the perfect spot for a picnic with a bottle of Bordeaux. "
        "A short walk north across the Seine brings you to the golden dome of Les Invalides, "
        "Napoleon Bonaparte's tomb, and the military history of France.",
        {"city": "Paris", "section": "landmarks"},
    ),
    (
        "Paris is divided into 20 arrondissements, each with its own character. The Marais (3rd "
        "and 4th) is the historic Jewish quarter, packed with medieval streets, contemporary "
        "galleries, and some of the city's best falafel. Saint-Germain-des-Prés (6th) is the "
        "literary heartland where Sartre and Beauvoir held court at Café de Flore. Montmartre "
        "(18th) offers the white domes of Sacré-Cœur, bohemian street artists, and sweeping "
        "city views from the highest point in Paris. The Canal Saint-Martin neighbourhood "
        "has become a hipster haven of independent coffee shops, record stores, and weekend "
        "picnics along the iron footbridges. Paris by bike is increasingly popular, with an "
        "extensive Vélib' sharing network covering every arrondissement.",
        {"city": "Paris", "section": "neighbourhoods"},
    ),

    # ── TOKYO ──────────────────────────────────────────────────────────────────

    (
        "Tokyo, Japan's sprawling capital, is a city of staggering contrasts: ancient Shinto "
        "shrines stand metres from soaring glass towers, and serene bamboo gardens sit beside "
        "neon-lit entertainment districts. With a metropolitan population of nearly 38 million, "
        "it is the most populous urban agglomeration on earth. Originally a small fishing village "
        "called Edo, it became the seat of the Tokugawa shogunate in 1603 and was renamed Tokyo "
        "('Eastern Capital') in 1869 when Emperor Meiji moved his court there. Devastated by the "
        "1923 Great Kanto Earthquake and Allied bombing in World War II, Tokyo rebuilt itself into "
        "a global metropolis of extraordinary efficiency, cleanliness, and cultural vitality.",
        {"city": "Tokyo", "section": "history"},
    ),
    (
        "Tokyo has more Michelin stars than any other city in the world — a staggering testament "
        "to the Japanese obsession with craft and perfection. Tsukiji Outer Market remains the "
        "best place to eat fresh sushi at dawn, while Toyosu Market supplies the world's finest "
        "tuna to restaurants across the city. Ramen in Tokyo comes in dozens of regional styles; "
        "the shoyu (soy-sauce) broth of the Tokyo style is a revelation. Yakitori — charcoal-grilled "
        "chicken skewers — eaten in the smoky alleyways under the Yurakucho railway arches is a "
        "quintessential after-work ritual. Depachika — the basement food halls of department stores "
        "like Isetan and Takashimaya — are edible wonderlands of wagashi sweets, bento boxes, and "
        "premium wagyu beef.",
        {"city": "Tokyo", "section": "food"},
    ),
    (
        "The Senso-ji Temple in Asakusa is Tokyo's oldest and most visited, its great Kaminarimon "
        "gate flanked by massive red paper lanterns. The approach, Nakamise-dori, is lined with "
        "stalls selling traditional crafts and street snacks. In contrast, the Meiji Jingu Shrine "
        "in Harajuku is an island of forest tranquillity in the heart of the city, dedicated to "
        "Emperor Meiji. The teamLab Borderless digital art museum in Odaiba is a globally unique "
        "experience where visitors walk through immersive, room-sized interactive light installations. "
        "Shibuya Crossing — the world's busiest pedestrian intersection — is best viewed from the "
        "Starbucks or Mag's Park above, where up to 3,000 people cross simultaneously on every signal.",
        {"city": "Tokyo", "section": "culture"},
    ),
    (
        "Tokyo's 23 special wards each offer distinct experiences. Shinjuku is the city's commercial "
        "and entertainment mega-hub, home to the world's busiest railway station (3.5 million "
        "daily passengers), the Golden Gai warren of tiny bars, and Kabukicho — Japan's largest "
        "nightlife district. Harajuku is the epicentre of youth fashion; its backstreets hide "
        "designer boutiques and vintage stores. Akihabara, once an electronics bazaar, is now "
        "the global capital of anime, manga, and gaming culture. Yanaka, largely undamaged by "
        "wartime bombing, preserves a shitamachi (old downtown) atmosphere of narrow lanes, "
        "independent craftsmen's shops, and neighbourhood temples.",
        {"city": "Tokyo", "section": "neighbourhoods"},
    ),
    (
        "Tokyo's transport system is the envy of urban planners worldwide. The JR Yamanote Line "
        "loops around the inner city's major hubs, while the Tokyo Metro and Toei subway systems "
        "form a dense underground web reaching every corner of the city. Trains run on time to "
        "the second and are immaculately clean. The IC card Suica or Pasmo can be loaded at any "
        "machine and used on virtually all public transport — buses, trains, and even taxis. "
        "For day trips, the shinkansen bullet train connects Tokyo to Kyoto in just 2 hours 15 "
        "minutes. Cherry blossom season (late March to mid-April) transforms parks like Shinjuku "
        "Gyoen and Ueno into pink-canopied celebrations.",
        {"city": "Tokyo", "section": "transport_and_seasons"},
    ),

    # ── NEW YORK ───────────────────────────────────────────────────────────────

    (
        "New York City, the most populous city in the United States, sits at the mouth of the "
        "Hudson River on the northeastern Atlantic coast. It comprises five boroughs — Manhattan, "
        "Brooklyn, Queens, the Bronx, and Staten Island — and is home to some 8.3 million residents "
        "from virtually every nation on earth. Originally settled by the Dutch as New Amsterdam in "
        "1626, it was seized by the English in 1664 and renamed after the Duke of York. By the late "
        "19th century, waves of European immigration had transformed it into the world's premier "
        "gateway city; Ellis Island processed over 12 million immigrants between 1892 and 1954. "
        "Today New York is a global hub of finance, fashion, media, and culture.",
        {"city": "New York", "section": "history"},
    ),
    (
        "New York's food scene is among the most diverse on the planet, reflecting its immigrant "
        "heritage. A classic New York-style pizza — thin, foldable, with a slightly charred crust — "
        "is best eaten standing at a counter in a no-frills slice joint. The city's bagels, made "
        "with high-gluten flour and boiled before baking, are legendary; H&H on the Upper West Side "
        "and Russ & Daughters on the Lower East Side are institutions. Chinatown in Lower Manhattan "
        "and Flushing, Queens offer some of the most authentic Chinese, Korean, and Taiwanese food "
        "outside Asia. The city has more than 26,000 restaurants; from street-cart halal chicken "
        "and rice to tasting menus by Daniel Humm at Eleven Madison Park.",
        {"city": "New York", "section": "food"},
    ),
    (
        "Central Park, an 843-acre green rectangle in the heart of Manhattan, is one of the "
        "world's most famous urban parks. Designed by Frederick Law Olmsted and Calvert Vaux, "
        "it receives over 42 million visitors annually — joggers, picnickers, ice skaters in "
        "winter, and free Shakespeare performances in summer. The Metropolitan Museum of Art, "
        "on the park's eastern edge, houses over two million works spanning 5,000 years of "
        "human creativity. The Museum of Modern Art (MoMA) in Midtown holds Picasso's Les "
        "Demoiselles d'Avignon and Warhol's Campbell's Soup Cans. The Brooklyn Museum, the "
        "Guggenheim, and the Whitney complete a cultural offering unmatched in any other city.",
        {"city": "New York", "section": "culture"},
    ),
    (
        "The Statue of Liberty, a gift from France unveiled in 1886, stands on Liberty Island "
        "in New York Harbour and remains a universal symbol of freedom and welcome. The Empire "
        "State Building, completed in 1931, dominated the skyline for four decades and still "
        "offers some of the city's finest views from its 86th-floor observation deck. One World "
        "Trade Center, the tallest building in the Western Hemisphere at 541 metres, includes "
        "the 9/11 Memorial and Museum at its base — a deeply moving tribute to the 2,977 victims "
        "of the September 11, 2001 attacks. The Brooklyn Bridge, an engineering marvel of 1883, "
        "carries over 100,000 vehicles and pedestrians daily.",
        {"city": "New York", "section": "landmarks"},
    ),
    (
        "Manhattan's grid of numbered streets and avenues makes navigation remarkably simple. "
        "Times Square dazzles with its towering LED billboards 24 hours a day and hosts the "
        "world's most watched New Year's Eve ball drop. The High Line — a 2.3-kilometre elevated "
        "park built on a disused freight rail line — threads through the Meatpacking District and "
        "Chelsea, offering art installations, food vendors, and sweeping Hudson River views. "
        "SoHo's cast-iron architecture houses high-end fashion boutiques; Williamsburg in "
        "Brooklyn is a creative hub of independent music venues, artisan coffee shops, and "
        "weekend flea markets. The NYC Subway, open 24 hours every day of the year, is the "
        "backbone of the city's movement.",
        {"city": "New York", "section": "neighbourhoods"},
    ),
]


# ── Seeding logic ─────────────────────────────────────────────────────────────

def seed(force: bool = False) -> None:
    """
    Seed the vector store with SEED_DOCUMENTS.

    Args:
        force: If True, re-seed even if documents already exist.
    """
    from src.utils.logging import get_logger
    from src.vectorstore.client import collection_count, upsert_documents

    log = get_logger(__name__)

    current_count = collection_count()
    if current_count >= len(SEED_DOCUMENTS) and not force:
        log.info("seed.skip", reason="already seeded", count=current_count)
        print(f"✓ Vector store already has {current_count} documents — skipping seed.")
        return

    texts     = [doc for doc, _ in SEED_DOCUMENTS]
    metadatas = [meta for _, meta in SEED_DOCUMENTS]
    ids       = [f"{meta['city'].lower().replace(' ', '_')}_{i}" for i, (_, meta) in enumerate(SEED_DOCUMENTS)]

    log.info("seed.start", documents=len(texts))
    upsert_documents(texts=texts, metadatas=metadatas, ids=ids)
    log.info("seed.complete", documents=len(texts))

    print(f"✓ Seeded {len(texts)} documents into vector store.")
    print(f"  Cities: Paris ({sum(1 for _, m in SEED_DOCUMENTS if m['city']=='Paris')} chunks), "
          f"Tokyo ({sum(1 for _, m in SEED_DOCUMENTS if m['city']=='Tokyo')} chunks), "
          f"New York ({sum(1 for _, m in SEED_DOCUMENTS if m['city']=='New York')} chunks)")


if __name__ == "__main__":
    import os
    from pathlib import Path

    # Allow running from project root
    root = Path(__file__).parent.parent.parent
    os.chdir(root)

    # Load .env if present
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    force_flag = "--force" in sys.argv
    seed(force=force_flag)
