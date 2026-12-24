"""Approved opening roster, local culture assignments and regional targets."""

TIER2 = set(("ZZZ" + name) for name in """
EASTERNTHRACEWOOD DIYARBAKIRCITY ATTICAPORT THESSALIAWOOD WESTERNTHRACECITY
CONNECTICUT GEORGIA DELAWARECITY FLORIDACITY IDAHOWOOD ILLINOISCITY ILLINOISWOOD
IOWAFARM NEWHAMPSHIREWOOD NEWMEXICOFARM NEWYORKFARM OREGONMINE SOUTHCAROLINAMINE
WISCONSINMINE WYOMINGMINE""".split()) | {"WAK", "WWA"}
SURVIVORS = set("WNZ WIS WTS WAK WPT WMG WHY WPX WMN WGL WFI WUY WWA".split())
# Starting laws only. Never grant the technology or relax normal enactment rules.
LAW_TECH_EXCEPTIONS = {
    (tag, law, tech)
    for law, tech, tags in (
        ("law_single_party_state", "political_agitation", """
            ZZZDELHIFARM ZZZGOIASWOOD ZZZGOLDCOASTWOOD ZZZHENANCITY ZZZMEXICOCITY
            ZZZRYAZANFARM ZZZSANTIAGOWOOD ZZZSENEGALPORT ZZZZHILIWOOD"""),
        ("law_outlawed_dissent", "political_agitation", "ZZZMEXICOCITY ZZZSENEGALPORT"),
        ("law_command_economy", "central_planning", """
            ZZZCHONGQINGMINE ZZZGEORGIA ZZZGUIZHOUFARM ZZZSHANXIMINE ZZZSICHUANCITY
            ZZZSOUTHERNMANCHURIA ZZZURAL ZZZWESTERNHUBEIFARM ZZZXIANWOOD ZZZZHILIWOOD"""),
    )
    for tag in tags.split()
}

PERTH = "STATE_WESTERN_AUSTRALIA"
PERTH_POPULATION = 2_947_600
FOOTHOLDS = {"STATE_SOUTH_AUSTRALIA": 74_200, "STATE_VICTORIA": 88_600}
REINFORCEMENTS = dict(WIS=1_243_800, WPX=2_186_400, WFI=2_241_700,
                      WGL=2_164_900, WAK=2_638_500)
FLEET_REGIONS = dict(WNZ="oceania", WHY="oceania", WUY="brazil", WPT="la_plata",
                     WWA="oceania", WTS="oceania", WAK="pacific_coast",
                     WIS="northern_europe", WMG="east_africa", WFI="oceania",
                     WGL="northern_europe", WPX="indonesia")
MAJOR = set("WNZ WHY WUY WPT WWA WTS WAK".split())
CORE = MAJOR | {"WIS"}
# The compatibility layer shadows Tech & Res's modern transport definition.
# All three designs use the vanilla 200-crew transport unlocked by ironclad_tech.
FLEETS = {
    "major": dict(aircraft_carrier=2, super_dreadnought=2, light_cruiser=4,
                  destroyer=8, submarine=4, troop_ship=6),
    "iceland": dict(aircraft_carrier=1, dreadnought=1, light_cruiser=2,
                    destroyer=6, submarine=2, troop_ship=5),
    "mid": dict(dreadnought=1, light_cruiser=3, destroyer=5, submarine=2, troop_ship=4),
}


def fleet_composition(tag):
    return FLEETS["major" if tag in MAJOR else "iceland" if tag == "WIS" else "mid"]


BARRACKS = set("WMN WMG WNZ WPX WPT WUY".split())
SPARSE = set("M32 K14 L00 N12".split())
# Preserve the upstream selection before relocating France and adding the Urals.
SELECTION_QUOTAS = dict(
    southern_europe=11, eastern_europe=8, russia=7, western_europe=9,
    balkans=9, north_africa=6, central_america=9, northern_europe=6,
    central_europe=6, siberia=3, central_asia=5, canada=3, east_africa=10,
    west_africa=10, northeast_asia=8, oceania=9, nile_basin=4, arabia=2,
    indochina=4, atlantic_coast=11, great_plains=3, pacific_coast=3,
    near_east=4, andes=3, southern_africa=3, equatorial_africa=7, himalayas=2,
    la_plata=4, north_india=10, south_india=6, south_china=10, north_china=9,
    indonesia=8, brazil=6, greater_persia=7, gran_colombia=3,
)
QUOTAS = dict(SELECTION_QUOTAS, western_europe=8, southern_europe=12, siberia=4)
PARIS = "ZZZILEDEFRANCE"
ISLAND = "ZZZINDIANOCEANTERRITORY"
# City states without a land or strait frontier with a decentralized country.
ISLAND_RESETTLEMENT = {"ZZZAZORESFARM", "ZZZBALEARICISLANDSPORT", "ZZZBERMUDACITY", ISLAND}
REGIMES = {"ZZZRHONE": ("STATE_RHONE", 2_500_000), "ZZZURAL": ("STATE_URAL", 2_100_000)}
# Only decentralized portions of the western rail corridor participate.
EVACUATION = {"STATE_" + s for s in """
INGRIA TVER MOSCOW RYAZAN KURSK TAMBOV CHUVASHIA KAZAN
TARTARIA SAMARA VYATKA PERM""".split()}
PRIMARY = {"WAK": "anglo_canadian", "WNZ": "maori", "WPT": "chilean",
           "ZZZBUENOSAIRES": "argentine"}
NAMES = {
    "N83": ("Île-de-France Communities", "法兰西岛各市镇"),
    "ZZZRHONE": ("Rhône Administration", "罗讷州政权"),
    "ZZZURAL": ("Ural Military District", "乌拉尔军区"),
    ISLAND: ("Port Louis", "路易港邦"),
    "ZZZMEXICOCITY": ("Mexico City", "墨西哥城邦"),
    "ZZZLOWEREGYPTFARM": ("Banha Valley District", "本哈河谷区"),
    "ZZZSHANDONGWOOD": ("Yantai Port Authority", "烟台港务区"),
    "ZZZXIANWOOD": ("Yan’an District", "延安管区"),
    "ZZZGUIZHOUFARM": ("Zhaotong District", "昭通管区"),
}
RELATIONS = [
    ("ZZZBUENOSAIRES", "WUY", -30), ("ZZZBUENOSAIRES", "WPT", -35),
    ("WUY", "WPT", -15), ("WTS", "ZZZQUEENSLAND", -20), ("WNZ", "WWA", 15),
    ("ZZZGEORGIA", "ZZZCONNECTICUT", -25), ("ZZZILLINOISCITY", "ZZZILLINOISWOOD", -20),
    ("ZZZALEPPO", "ZZZSYRIA", -25), ("ZZZEASTGALICIA", "ZZZWESTGALICIA", -25),
    ("ZZZEASTERNTHRACEWOOD", "ZZZWESTERNTHRACECITY", -20),
]
# State, hub type, English and simplified Chinese names. IDs follow Firefall.
NEW = [
    ("BIHAR", "city", "Patna City", "巴特那城邦"),
    ("CENTRAL_PROVINCES", "city", "Nagpur City", "那格浦尔城邦"),
    ("SINDH", "port", "Karachi Port", "卡拉奇港邦"),
    ("BOMBAY", "port", "Bombay Port", "孟买港邦"),
    ("CEYLON", "port", "Galle Port", "加勒港邦"),
    ("HYDERABAD", "city", "Hyderabad City", "海得拉巴城邦"),
    ("SICHUAN", "city", "Chengdu City", "成都城邦"),
    ("HUNAN", "city", "Changsha City", "长沙城邦"),
    ("ZHEJIANG", "port", "Wenzhou Port", "温州港邦"),
    ("HENAN", "city", "Zhengzhou City", "郑州城邦"),
    ("JIANGSU", "city", "Suqian City", "宿迁城邦"),
    ("WEST_JAVA", "city", "Batavia City", "巴达维亚城邦"),
    ("EAST_JAVA", "port", "Surabaya Port", "泗水港邦"),
    ("MINDANAO", "city", "Davao City", "达沃城邦"),
    ("SAO_PAULO", "city", "São Paulo City", "圣保罗城邦"),
    ("PERNAMBUCO", "port", "Aracaju Port", "阿拉卡茹港邦"),
    ("KABUL", "city", "Kabul City", "喀布尔城邦"),
    ("KHORASAN", "city", "Mashhad City", "马什哈德城邦"),
    ("CUNDINAMARCA", "city", "Bogotá City", "波哥大城邦"),
    ("ANTIOQUIA", "city", "Medellín City", "麦德林城邦"),
]
ADD = {("ZZZ" + tag): cultures.split() for tag, cultures in {
    "ARMENIACITY": "azerbaijani georgian", "QUETTACITY": "pashtun",
    "SLOVAKIAMINE": "czech", "BADENCITY": "alemannic", "SAVOYFARM": "alemannic",
    "EASTERNSERBIA": "albanian", "THESSALIAWOOD": "albanian", "CROATIAWOOD": "slovene",
    "KAUNASCITY": "latvian", "TARTUCITY": "latvian", "HILLPUNJABFARM": "kashmiri",
    "FERGANAFARM": "kirgiz", "TIANSHANCITY": "kirgiz", "BANGKOKFARM": "khmer",
    "ANNAMFARM": "khmer", "ICAFARM": "bolivian quechua aimara",
    "TARAPACAMINE": "bolivian quechua aimara", "ALTOPARAGUAYWOOD": "bolivian quechua aimara",
    "HONDURASPORT": "salvadoran nicaraguan", "COSTARICAWOOD": "nicaraguan",
    "YORUBASTATESPORT": "ibo ibibio ijaw fon", "GOLDCOASTWOOD": "mossi fon",
    "ZAMBIACITY": "shona", "ZAMBEZIAPORT": "shona", "CONGOCITY": "mongo",
    "UBANGISHARIFARM": "mongo", "BOTSWANAFARM": "herero khoisan",
}.items()}
REMOVE = {("ZZZ" + tag): cultures.split() for tag, cultures in {
    "NIGERIAFARM": "british", "BOTSWANAFARM": "british", "SIERRALEONECITY": "british",
    "SENEGALPORT": "french", "GABONMINE": "french", "ZAMBEZIAWOOD": "portuguese",
    "ZAMBEZIAPORT": "portuguese", "LOURENCOMARQUESPORT": "portuguese",
    "WESTSAHARAPORT": "spanish", "WESTSAHARAFARM": "spanish", "SOUTHSUMATRACITY": "dutch",
    "SOLOMONISLANDSWOOD": "british", "COSTARICAWOOD": "german", "SANTIAGOWOOD": "german",
    "TARAPACAMINE": "german spanish", "PANAMAPORT": "spanish", "SINALOAWOOD": "spanish",
    "NEWHAMPSHIREWOOD": "french", "NEWMEXICOFARM": "spanish", "NEWYORKFARM": "italian",
}.items()}
REMOVE.update({"WPX": ["british"], "WFI": ["british"]})
AVOID = {"ZZZ" + name for name in """
FRENCHLOWCOUNTRIESPORT ALENTEJOFARM BUKOVINACITY TARTUWOOD TRAVANCOREFARM
DEIREZZORFARM OUTERMANCHURIAFARM NORTHERNTRANSYLVANIAWOOD SHAOZHOUMINE""".split()}
POOL_REGIONS = {"north_india", "south_china", "north_china"}

def new_tag(state, hub):
    return "ZZZ" + state.replace("_", "") + hub.upper()
