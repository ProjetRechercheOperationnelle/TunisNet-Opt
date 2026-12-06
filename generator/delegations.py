"""Délégations du Grand Tunis (gouvernorats de Tunis, Ariana, Ben Arous, Manouba).

Coordonnées : centre approximatif de chaque délégation.
Population : recensement général de la population et de l'habitat (RGPH) du
6 novembre 2024, Institut National de la Statistique (INS), chiffres par délégation
repris par citypopulation.de. Totaux 2024 : Tunis 1 075 306, Ariana 668 552,
Ben Arous 722 828, Manouba 418 354 (Grand Tunis : 2 885 040, 48 délégations).
"""

# (nom, gouvernorat, lat, lon, population)
DELEGATIONS = [
    # Tunis
    ("Tunis Médina", "Tunis", 36.7990, 10.1700, 17_376),
    ("Bab El Bhar", "Tunis", 36.7995, 10.1815, 30_322),
    ("Bab Souika", "Tunis", 36.8070, 10.1650, 25_142),
    ("Sidi El Béchir", "Tunis", 36.7900, 10.1780, 25_044),
    ("Cité El Khadra", "Tunis", 36.8330, 10.1920, 30_345),
    ("Djebel Jelloud", "Tunis", 36.7660, 10.2000, 24_183),
    ("El Kabaria", "Tunis", 36.7630, 10.1830, 83_856),
    ("El Menzah", "Tunis", 36.8420, 10.1800, 40_738),
    ("El Omrane", "Tunis", 36.8250, 10.1500, 37_678),
    ("El Omrane Supérieur", "Tunis", 36.8370, 10.1380, 57_993),
    ("El Ouardia", "Tunis", 36.7720, 10.1900, 30_143),
    ("Ettahrir", "Tunis", 36.8180, 10.1330, 19_679),
    ("Ezzouhour", "Tunis", 36.8000, 10.1250, 35_484),
    ("Hraïria", "Tunis", 36.7820, 10.1130, 118_229),
    ("Séjoumi", "Tunis", 36.7850, 10.1450, 28_387),
    ("Sidi Hassine", "Tunis", 36.7700, 10.0900, 129_888),
    ("Le Bardo", "Tunis", 36.8090, 10.1340, 68_799),
    ("La Goulette", "Tunis", 36.8180, 10.3050, 48_382),
    ("Le Kram", "Tunis", 36.8330, 10.3150, 88_302),
    ("Carthage", "Tunis", 36.8530, 10.3300, 22_203),
    ("La Marsa", "Tunis", 36.8780, 10.3250, 113_133),
    # Ariana
    ("Ariana Ville", "Ariana", 36.8625, 10.1956, 109_693),
    ("La Soukra", "Ariana", 36.8800, 10.2500, 159_862),
    ("Raoued", "Ariana", 36.9300, 10.1800, 141_471),
    ("Ettadhamen", "Ariana", 36.8400, 10.1000, 79_133),
    ("Mnihla", "Ariana", 36.8550, 10.1100, 116_327),
    ("Kalâat el-Andalous", "Ariana", 37.0600, 10.1200, 32_520),
    ("Sidi Thabet", "Ariana", 36.9100, 10.0400, 29_546),
    # Ben Arous
    ("Ben Arous", "Ben Arous", 36.7530, 10.2280, 29_170),
    ("Bou Mhel el-Bassatine", "Ben Arous", 36.7300, 10.2900, 50_817),
    ("El Mourouj", "Ben Arous", 36.7300, 10.2100, 121_712),
    ("Nouvelle Médina", "Ben Arous", 36.7300, 10.1800, 60_401),
    ("Mégrine", "Ben Arous", 36.7700, 10.2330, 25_863),
    ("Radès", "Ben Arous", 36.7680, 10.2750, 63_042),
    ("Ezzahra", "Ben Arous", 36.7440, 10.3080, 35_241),
    ("Hammam Lif", "Ben Arous", 36.7300, 10.3400, 41_738),
    ("Hammam Chott", "Ben Arous", 36.7200, 10.3800, 34_341),
    ("Fouchana", "Ben Arous", 36.7000, 10.1700, 100_868),
    ("Mohamedia", "Ben Arous", 36.6800, 10.1600, 84_465),
    ("Mornag", "Ben Arous", 36.6800, 10.2900, 75_170),
    # Manouba
    ("Manouba", "Manouba", 36.8100, 10.0970, 62_945),
    ("Douar Hicher", "Manouba", 36.8300, 10.0900, 88_335),
    ("Oued Ellil", "Manouba", 36.8340, 10.0420, 81_040),
    ("Mornaguia", "Manouba", 36.7600, 10.0100, 44_764),
    ("Jedaida", "Manouba", 36.8500, 9.9300, 52_713),
    ("Tebourba", "Manouba", 36.8300, 9.8400, 46_074),
    ("El Battan", "Manouba", 36.8000, 9.8500, 21_018),
    ("Borj El Amri", "Manouba", 36.7100, 9.9300, 21_465),
]

# Lieux sensibles : la zone la plus proche de chacun est marquée `sensible`
# (servie obligatoirement et doublement couverte dans M1).
POI_SENSIBLES = [
    ("Aéroport Tunis-Carthage", 36.8510, 10.2270),
    ("Hôpital Charles Nicolle", 36.8025, 10.1625),
    ("Kasbah (ministères)", 36.7990, 10.1690),
    ("Assemblée, Le Bardo", 36.8090, 10.1340),
    ("Port de Radès", 36.7960, 10.2800),
    ("Hôpital La Rabta", 36.8045, 10.1515),
    ("Centre urbain nord", 36.8430, 10.1960),
    ("Hôpital régional Ben Arous", 36.7540, 10.2260),
]

# Nœuds cœur du backbone (centraux de l'opérateur, positions plausibles)
NOEUDS_COEUR = [
    ("Tunis Belvédère", 36.8200, 10.1780),
    ("Charguia", 36.8400, 10.2050),
]

# Dépôt du technicien de maintenance (M7)
DEPOT = ("Dépôt Charguia", 36.8450, 10.2080)
