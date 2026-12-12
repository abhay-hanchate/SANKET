"""Builds research/*.csv and research/SANKET_research_sources.xlsx.
Bibliographic metadata (title, authors, year, venue) comes from Crossref / arXiv / DataCite
JSON fetched on 2026-12-12; usage columns come from the project research docs."""
import csv, json, os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

OUT = sys.argv[1]
T = os.path.join(OUT, "meta")  # crossref/arxiv/datacite JSON snapshots
cr = json.load(open(os.path.join(T, "crossref.json"), encoding="utf-8"))
ax = json.load(open(os.path.join(T, "arxiv_datacite.json"), encoding="utf-8"))
ACC = "2026-12-12"

# ---------- 1. Research papers ----------
P_COLS = ["ID", "Title", "Authors", "Year", "Venue", "DOI / identifier", "Link", "Type",
          "Study details", "Key finding we use", "Used for (claim / decision)",
          "Feature / section", "Evidence label", "Verified how", "Caveats", "Accessed"]
# (doi_or_key, source, type, details, finding, used_for, section, label, caveat)
papers = [
 ("10.4103/0022-3859.201417","cr","Peer-reviewed","LTMGH Sion, Mumbai; 1,181 major-trauma patients (2014)","Transfers predicted death (OR 1.869, 95% CI 1.233-2.561); prehospital time did not","North-star metric 'First Hospital Right'; ranking prioritises the right first hospital over shortest drive","S3.5 ranking; Deck","OBS","Single centre, 2014 data"),
 ("10.1253/circrep.CR-22-0003","cr","Peer-reviewed (systematic review)","14 studies, 29,365 patients","Prehospital 12-lead ECG + destination notification: mortality OR 0.72 (0.61-0.85); door-to-balloon -26.2 min","Justifies hospital pre-alert and team activation","S4.2 hospital screen; S4.4 team-ready","OBS","Observational studies"),
 ("10.1161/JAHA.125.044364","cr","Peer-reviewed (meta-analysis)","19 studies, 16,485 patients","Direct-to-thrombectomy centre superior if secondary transfer adds > ~43 min","43-min stroke bypass note in ranking","S3.5 bypass check","OBS","Threshold is a pooled estimate"),
 ("10.1016/j.injury.2026.113100","cr","Peer-reviewed","Canadian L1 trauma registry, 7,843 patients","Transfer associated with worse mortality (aOR 4.17) when definitive care < 1 h","60-min reachability limit; direct-to-trauma-centre rule","S3.2 candidate filter","OBS","Canadian setting"),
 ("10.3171/2026.4.SPINE26178","cr","Peer-reviewed","Operative spine trauma","Direct admission to Level I trauma centre: lower mortality (aOR 0.62)","Supports capability-first ranking for trauma","S3.2; Deck","OBS","Spine trauma subgroup"),
 ("10.1377/hlthaff.2014.1462","cr","Peer-reviewed","AMI patients, California","Ambulance diversion: -4.6% revascularisation, +9.8% 1-yr mortality","Problem framing: cost of redirection","Deck","OBS","US data"),
 ("10.1186/s12245-025-00933-0","cr","Peer-reviewed (scoping review)","95 papers","Diversion-aversion measures show positive trend; diversion evidence mixed","Backup/standby design rationale","S4.3; S6.1","OBS","Mixed evidence"),
 ("10.1001/jamacardio.2016.5977","cr","Peer-reviewed","Tamil Nadu STEMI hub-and-spoke via 108","Angiography 35.0->60.8%, PCI 29.5->46.5%; 1-yr mortality aOR 0.76","STEMI cath-lab gate; 30-min thrombolysis-first rule; Indian feasibility","S3.2 capability gate; Deck","OBS","Tamil Nadu, not Mumbai"),
 ("10.4244/aij-d-21-00008","cr","Peer-reviewed","LMIC STEMI strategies","Hub-and-spoke strategies for LMICs","Context for STEMI pathway","Deck","OBS",""),
 ("10.5811/westjem.2018.12.40375","cr","Peer-reviewed","Prehospital STEMI ECG notifications","Push notifications reduce ED response time","Hospital screen alert design","S4.2","OBS",""),
 ("10.1016/j.annemergmed.2008.03.014","cr","Peer-reviewed (systematic review)","ED crowding literature","Causes/effects of crowding incl. diversion","Background for readiness concept","Deck","OBS",""),
 ("10.1177/09727531261452861","cr","Peer-reviewed","Jharkhand, 237 stroke patients","Only 6.3% within 4.5 h; first visit to non-specialist facility aOR 0.005","Wrong-first-facility evidence","Deck; S3.5","OBS","Small sample"),
 ("10.1007/s43465-021-00476-5","cr","Peer-reviewed","Chandigarh open fractures, 250 patients","213/250 referred; definitive surgery delayed for referred","Referral-delay evidence","Deck","OBS","Check full text before slide use"),
 ("10.4103/ijciis.ijciis_27_16","cr","Peer-reviewed","North-India level-2 trauma centre","Majority of trauma victims arrived as referrals (57.16%)","Referral share context","Deck","OBS",""),
 ("10.2196/mhealth.3293","cr","Peer-reviewed","Saga, Japan: tablets in 55 ambulances","Hospital-staff data entry only 46.11%","Why readiness is captured as live accept/decline, not dashboards","S4.2; Deck","OBS",""),
 ("10.3389/fpubh.2024.1391519","cr","Peer-reviewed","Osaka, 1,078,850 patients","Difficulty in hospital acceptance 3.8%; Japan national KPI","'Patients who tried 2+ hospitals' counter","S9.1 trust metrics","OBS","Japan definition is >=4 calls"),
 ("10.1186/1865-1380-6-15","cr","Peer-reviewed","University hospital ED","Ambulance offload delay rises with crowding (NEDOCS, p<0.001)","Future readiness inference (not in MVP)","Deck","OBS",""),
 ("10.1016/j.cjco.2024.06.012","cr","Peer-reviewed (meta-analysis)","17 studies, 4,306 patients","ECG transmission: door-to-device -33.3 min; mortality OR 0.53","Team-ready activation value","S4.4; Deck","OBS","High heterogeneity (I2 99%)"),
 ("10.1212/WNL.0000000000213570","cr","Peer-reviewed","Two Dutch cohorts","RACE best LVO scale (AUROC 0.81)","Stroke condition capture (future RACE input)","S5.6; Deck","OBS",""),
 ("10.1007/s00068-026-03175-8","cr","Peer-reviewed","Dutch TraumaTriage model","External c-statistic 0.850 for ISS>=16","Patient-side need model (future)","Deck","OBS",""),
 ("10.1371/journal.pone.0289429","cr","Peer-reviewed","Ontario prehospital data","Admission prediction AUC 0.77-0.78","Patient-side prediction precedent","Deck","OBS",""),
 ("10.1080/23288604.2024.2380251","cr","Peer-reviewed","MEMS Nov-2022, 38,823 calls","58% of 108 calls are hospital-to-hospital transfers","Context for refer mode (out of MVP scope)","Deck","OBS","Statewide"),
 ("10.1038/s41598-023-48713-1","cr","Peer-reviewed","Same MEMS data","Scene-to-hospital 39.4 min; Mumbai handover 23 min","Pre-alert lead-time calculation","Deck","OBS","Statewide means"),
 ("10.1038/s41598-020-70524-x","cr","Peer-reviewed","Road-network flood model","Flood contagion over road networks","Background for flood routing","Deck","OBS",""),
 ("10.1214/13-AOAS626","cr","Peer-reviewed","Ambulance GPS data","Bayesian per-segment ambulance travel times","Rationale for drive-time ranges","S3.3","OBS",""),
 ("10.1016/j.ijgo.2015.07.009","cr","Peer-reviewed","JJ + LTMGH Sion, 877 women","68.2% faced unavailable treatment at lower facilities first","Obstetric capability gate (OT + blood + NICU)","S3.2","OBS",""),
 ("10.1016/j.jclinepi.2016.01.004","cr","Peer-reviewed","TITCO vs NTDB","TITCO early mortality 8% vs NTDB 1-2%","TITCO context","S1.11","OBS",""),
 ("2610.31944","ax","Preprint (arXiv)","Skane, 2 years ambulance data","Context-adaptive prediction intervals for ambulance ETA","Showing ETA as a range, not a point","S3.3","OBS","Preprint"),
 ("2610.31968","ax","Preprint (arXiv)","Ambulance travel times","Commercial navigation misses ambulance dynamics","Caveat on vendor ETAs","S3.3","OBS","Preprint"),
 ("2611.02479","ax","Preprint (arXiv)","Hanoi, GraphHopper","Departure-only routing sent 7.8% of trips into roads flooded on arrival; forecast-aware cost +9.2 s","Flood avoidance via GraphHopper custom areas","S3.4","OBS","Preprint"),
 ("2104.02276","ax","Preprint (arXiv)","Road inundation, traffic-speed data","Inundation predicted 2-4 h ahead from speed (precision >98%)","Future flood inference from fleet speeds","Deck","OBS","Preprint"),
 ("2201.01846","ax","Preprint (arXiv)","St Petersburg dispatch","Hospitals as strategic players","Trust score rationale","S9.1","OBS","Preprint"),
 ("2406.04111","ax","Preprint (arXiv)","Sentinel-1 benchmark","Urban SAR flood mapping is hard","Why satellites are not used for live flooding","Deck","OBS","Preprint"),
 ("2411.04153","ax","Preprint (arXiv, review)","Urban SAR flood review","Data/resolution gaps for urban SAR","Why satellites are not used for live flooding","Deck","OBS","Preprint"),
 ("2011.06058","ax","Preprint (arXiv)","ED capacity forecasting (GP)","24-h ED capacity tiers, R2 0.82","Future readiness forecasting","Deck","OBS","Preprint"),
 ("2605.23378","ax","Preprint (arXiv)","Hong Kong FSD","Dispatch under travel-time uncertainty","Rationale for ranges","S3.3","OBS","Preprint"),
 ("titco","ax","Dataset (Zenodo, CC BY 4.0)","16,000 trauma patients: KEM, LTMGH Sion, JPNATC, SSKM; 2013-15","Transferred: median 14 h vs 1.5 h to definitive care; 1.3% vs 39.5% within 1 h (our analysis)","On-screen real facts (titco_facts.json); deck headline","S1.11; Deck","DER (real data)","Data 2013-15; adjusted mortality OR 1.07 NS"),
]
P = []
for i, (k, src, typ, det, find, use, sec, lab, cav) in enumerate(papers, 1):
    m = (cr if src == "cr" else ax).get(k, {})
    if k == "titco":
        doi, link, ver = "10.5281/zenodo.7832819", "https://doi.org/10.5281/zenodo.7832819", "DataCite API"
        venue = "Zenodo"
    elif src == "ax":
        doi, link, ver, venue = "arXiv:" + k, "https://arxiv.org/abs/" + k, "arXiv API", "arXiv"
    else:
        doi, link, ver, venue = k, "https://doi.org/" + k, "Crossref API", m.get("venue", "").replace("&amp;", "&")
    P.append([f"RP{i:02d}", m.get("title", ""), m.get("authors", ""), m.get("year", ""), venue,
              doi, link, typ, det, find, use, sec, lab, ver, cav, ACC])
P.append([f"RP{len(P)+1:02d}", "Hospital acceptance prediction for EMS (J-STAGE)", "Maeda; Kubota", "", "Japan Journal of Medical Informatics 44(5):223",
          "J-STAGE jami/44/5/44_44.223", "https://www.jstage.jst.go.jp/article/jami/44/5/44_44.223", "Peer-reviewed",
          "Japan EMS inquiries", "ML hospital selection cut inquiries 20.55-21.44%; 'uncertain acceptance' cases remain",
          "Prior art; why we close prediction with a live accept/decline", "S4.1; Deck", "OBS",
          "J-STAGE page (no Crossref DOI)", "Full title and author list not recorded; year not recorded", ACC])

# ---------- 2. Online sources ----------
O_COLS = ["ID", "Title / description", "Publisher", "Date", "URL", "Category",
          "Claim we use", "Used for", "Feature / section", "Reliability", "Accessed", "Notes"]
O = [
 ["HT: Govandi man dies after being denied treatment in Shatabdi","Hindustan Times","2025-04-10","https://www.hindustantimes.com/cities/mumbai-news/govandi-man-dies-after-being-denied-treatment-in-shatabdi-101744225926249.html","News","Shatabdi -> Rajawadi -> Sion bounce; died","Problem story","Deck","Medium (news)"],
 ["HT: Accident victim dies after being taken from one hospital to another","Hindustan Times","2023-06-14","https://www.hindustantimes.com/cities/mumbai-news/accident-victim-dies-after-being-taken-from-one-hospital-to-another-101686772022100.html","News","Refused at Sion ('no ventilator')","Problem evidence","Deck","Medium (news)"],
 ["HT: 18-month-old in coma after civic hospitals turn him away","Hindustan Times","2025-10-06","https://www.hindustantimes.com/cities/mumbai-news/18monthold-in-coma-after-civic-run-hospitals-turn-him-away-101759776819924.html","News","Turned away; no ICU bed","Problem evidence","Deck","Medium (news)"],
 ["HT: Sick Bay: peripheral hospitals turn away critical patients","Hindustan Times","2025-11-10","https://www.hindustantimes.com/cities/mumbai-news/sick-bay-with-few-intensivists-on-rolls-peripheral-hospitals-turn-away-critical-patients-101762714432068.html","News","Peripheral hospitals lack ICU/intensivists","Problem evidence","Deck","Medium (news)"],
 ["HT: Patients stranded by shortfall in ambulances","Hindustan Times","2025-09-24","https://www.hindustantimes.com/cities/mumbai-news/patients-left-stranded-by-shortfall-in-ambulances-and-poor-management-101758654628878.html","News","91 ambulances in Mumbai fleet; 'no ICU beds' at KEM","Problem evidence","Deck","Medium (news)"],
 ["Mid-day: 937 ambulances for 12.87 crore people","Mid-day","2025-03-15","https://www.mid-day.com/mumbai/mumbai-news/article/maharashtras-scary-shortfall-937-ambulances-for-1287-crore-people-23499817","News","91 MEMS ambulances for >1.25 crore in Mumbai","Context","Deck","Medium (news citing MEMS)"],
 ["HT Pune: Inquiry into 108 services","Hindustan Times","2026-03-24","https://www.hindustantimes.com/cities/pune-news/inquiry-underway-into-108-emergency-ambulance-services-prakash-abitkar-101774290990868.html","News","108 response norm 20 min urban","Context","Deck","Medium (news)"],
 ["Indian Express: TomTom Traffic Index 2025","Indian Express","2026-01-23","https://indianexpress.com/article/trending/top-10-listing/top-10-most-congested-indian-cities-in-2025-tomtom-traffic-index-10490097/","News (citing TomTom)","Mumbai metro area 3rd most congested (61.5%)","Traffic justification","Deck; S1.10","Medium"],
 ["News18: Mumbaiites lost 126 hours to traffic","News18","2026-01-23","https://www.news18.com/cities/mumbai-news/mumbaiites-lost-126-hours-to-traffic-in-2025-s-lower-parel-andheri-bkc-hotspots-say-travellers-ws-kl-9852159.html","News","35 min 30 s per 10 km evening","Traffic justification","Deck","Medium"],
 ["FPJ: BMC boosts dewatering pumps; waterlogging spots rise 10%","Free Press Journal","2025","https://www.freepressjournal.in/mumbai/bmc-boosts-dewatering-pumps-to-547-mithi-river-desilting-pending-as-waterlogging-spots-rise-10","News","BMC waterlogging spots 453 -> 498","Flood spot count","S1.6; Deck","Medium (news citing BMC)"],
 ["FPJ: BMC proposes Rs 110-crore dewatering plan for hotspots","Free Press Journal","2025 (June)","https://www.freepressjournal.in/mumbai/mumbai-monsoon-preparedness-bmc-proposes-110-crore-dewatering-pump-plan-to-tackle-flooding-at-key-waterlogging-hotspots","News","Named hotspots: Milan Subway, Chunabhatti, Masjid Bunder, Kurla LBS Road, Wadala Fire Station Road","Flood spot list","S1.6","Medium (news citing BMC)"],
 ["FPJ: BMC to install IoT sensors after 80 new flood-prone spots","Free Press Journal","2025","https://www.freepressjournal.in/mumbai/mumbai-rains-bmc-to-install-iot-sensors-on-100-dewatering-pumps-after-80-new-flood-prone-spots-identified","News","80 new spots after May-2025 rains","Flood context","S1.6","Medium"],
 ["FPJ: BMC chief inspects flood-prone areas (Hindmata, Sion, Wadala)","Free Press Journal","2025-05","https://www.freepressjournal.in/amp/mumbai/mumbai-monsoon-2025-bmc-chief-bhushan-gagrani-inspects-flood-prone-areas-after-hindmata-sion-wadala-hit-by-waterlogging","News","Hindmata, Sion, Wadala waterlogged May 2025","Flood spot list","S1.6","Medium"],
 ["india.com: Mumbai rains, roads and subways closed","India.com","2025-08-19","https://www.india.com/news/india/mumbai-rains-roads-subways-closed-mumbai-palghar-thane-raigad-nasik-pune-satara-mrunaltai-gore-flyover-at-goregaon-lokhandwala-veera-desai-roadandheri-matunga-chembur-khar-dadar-east-kurla-8019474/","News","Waterlogging at Hindmata, Gandhi Market, King's Circle, Dadar, Andheri Subway","Flood spot list","S1.6","Medium"],
 ["Citizen Matters: BMC flood mitigation measures","Citizen Matters","undated","https://citizenmatters.in/mumbai-flood-mitigation-bmc/","Civic journalism","Chronic hotspots Parel, Hindmata, Milan Subway","Flood spot list","S1.6","Medium"],
 ["Mongabay: Why the city that never stops comes to a standstill when it rains","Mongabay India","2019-07","https://india.mongabay.com/2019/07/why-the-city-that-never-stops-comes-to-a-standstill-when-it-rains/","Journalism","Drains built for ~25 mm/h at low tide; upgrade to 50 mm/h","Flood threshold (25 / 50 mm/h)","S2.3; S3.4","Medium"],
 ["PreventionWeb: Why the city never stops comes to a standstill when it rains","UNDRR PreventionWeb","2019","https://www.preventionweb.net/news/india-why-city-never-stops-comes-standstill-when-it-rains","Republished journalism","Same drain-capacity figures","Flood threshold","S2.3; S3.4","Medium"],
 ["NIDM journal: Mumbai floods","National Institute of Disaster Management","2009","https://nidm.gov.in/journal/PDF/Journal/Journal20092/Journal20092b.pdf","Government journal","Drain capacity 25 mm/h; BRIMSTOWAD 50 mm/h","Flood threshold","S2.3; S3.4","High (govt)"],
 ["Lokmat: Drainage master plan for rain above 100 mm/h","Lokmat Times","undated","https://www.lokmattimes.com/national/mumbai-to-prepare-drainage-master-plan-to-manage-rains-above-100-mm-per-hour-maha-minister/","News","Plans for >100 mm/h in flood-prone areas","Flood context","S3.4","Medium"],
 ["FPJ: Ambulance stuck on WEH amid heavy showers","Free Press Journal","undated","https://www.freepressjournal.in/mumbai/mumbai-rains-don-bosco-school-bus-stuck-at-sions-gandhi-market-6-students-among-9-rescued-ambulance-stuck-on-weh-amid-heavy-showers-videos","News","Ambulance stranded in rain jam","Problem evidence","Deck","Medium"],
 ["Lokmat Times / Knocksense: Coastal Road tunnel no signal","Lokmat Times; Knocksense","2024","https://www.knocksense.com/","News","3.5 km tunnel, 5-10 min no mobile signal","Tunnel warning feature","S5.4","Medium (status may have changed)"],
 ["Google India blog: Android Emergency Location Service","Google","2025-12","https://blog.google/intl/en-in/","Vendor","ELS live in UP via 112","Future integration (not MVP)","Deck","Medium (vendor)"],
 ["Mumbai Live: fastest green corridor via Atal Setu","Mumbai Live","undated","https://www.mumbailive.com/en/civic/mumbai-traffic-police-create-fastest-green-corridor-for-heart-transplant-via-atal-setu-92749","News","Green corridors are manual","Context","Deck","Medium"],
 ["Inc42: RED.Health","Inc42","undated","https://inc42.com/startups/how-red-health-is-breaking-barriers-to-redefine-emergency-medical-response-in-india/","News","Private operator, proprietary dispatch","Competitor landscape","Deck","Medium"],
 ["ResearchGate: Hospital selection in EMS systems, literature review","ResearchGate","2021","https://www.researchgate.net/publication/353282369_Hospital_selection_in_emergency_medical_service_systems_A_literature_review","Academic summary page","Destination literature scarce; nearest rule most common","Ranking method","S3.5","Medium (DOI not recorded)"],
 ["TomTom: How to get an API key","TomTom","current","https://developer.tomtom.com/platform/documentation/my-tomtom/how-to-get-a-tomtom-api-key","Vendor docs","Key setup","Traffic setup","S1.10","High"],
 ["Open-Meteo forecast API docs","Open-Meteo","current","https://open-meteo.com/en/docs","Vendor docs","Hourly precipitation, no key","Rain feed","S1.9","High"],
 ["D'Anna et al.: mothership vs drip-and-ship meta-analysis (19 studies, 16,485 pts)","JAHA","2026","https://doi.org/10.1161/JAHA.125.044364","Peer-reviewed","Direct to thrombectomy centre when the avoided transfer delay exceeds ~43 min","Stroke bypass-check text","S3.5","High"],
 ["Geofabrik India downloads","Geofabrik","2026-12-12 (western-zone file)","https://download.geofabrik.de/asia/india.html","Data portal","India western-zone extract (224 MB) used for MMR crop","Road data","S1.1","High"],
 ["FPJ: BMC Lidar flood-detection pilot at Hindmata, Gandhi Market, Andheri Subway","Free Press Journal","2025-11-03","https://www.freepressjournal.in/mumbai/mumbai-bmc-plans-to-set-up-lidar-based-flood-detection-system-at-citys-chronic-waterlogging-spots-like-hindmata-gandhi-market-andheri-subway","News","Lidar pilot at Hindmata, Gandhi Market, Andheri Subway, Malad Subway (+2 holding ponds)","Flood spot list (quote machine-verified)","S1.6","Medium (news citing BMC)"],
 ["Mid-day: Heavy rain floods Hindmata, Gandhi Market, Andheri subway again","Mid-day","2025-09-16","https://www.mid-day.com/mumbai/mumbai-news/article/mumbai-heavy-rain-floods-hindmata-gandhi-market-andheri-subway-again-23594220","News","Hindmata (Dadar East) and Gandhi Market called chronic waterlogging spots","Flood spot list (quote machine-verified)","S1.6","Medium"],
 ["Mid-day: Andheri subway shut 10 times in July over flooding","Mid-day","2025-07-24","https://www.mid-day.com/mumbai/mumbai-news/article/mumbai-andheri-subway-shut-10-times-in-july-over-flooding-23586179","News","Andheri subway 'a known flooding hotspot every monsoon'; detours via Gokhale bridge / Balasaheb Thackeray flyover","Flood spot list (quote machine-verified)","S1.6","Medium (news citing BMC data)"],
 ["Mid-day (PTI): Andheri subway shut twice due to waterlogging","Mid-day / PTI","2023-06-30","https://www.mid-day.com/mumbai/mumbai-news/article/mumbai-rains-andheri-subway-shut-twice-due-to-waterlogging-water-stock-in-lakes-rises-23295194","News (wire)","Subway 'between Andheri and Jogeshwari railway stations'","Locating Andheri Subway on OSM (quote machine-verified)","S1.6","Medium"],
 ["HT: BMC identifies 270 spots prone to flooding","Hindustan Times","2016-05-31","https://www.hindustantimes.com/mumbai/bmc-identifies-270-spots-prone-to-flooding/story-DYuwBTbfT3sL8vdUjdhXnN.html","News","BMC list of 66 chronic spots incl. Hindmata, Road No. 24 Sion, Milan/Khar/Dahisar subways","Flood spot list (quote machine-verified)","S1.6","Medium (old: 2016)"],
 ["HT: Malad subway floods; waterlogging complaints at Dadar TT circle, King's Circle","Hindustan Times","2018-06-06","https://www.hindustantimes.com/mumbai-news/bmc-s-monsoon-preparedness-claim-goes-down-the-drain-as-malad-subway-floods/story-F1ES2nsN1hSIBobA3IWXOK.html","News","BMC waterlogging complaints: Dharavi, Dadar TT circle, King's Circle","Flood spot list (quote machine-verified)","S1.6","Medium (old: 2018)"],
 ["TOI: Why no mobile connectivity in Mumbai coastal road tunnel?","Times of India","2024-04-24","https://timesofindia.indiatimes.com/city/mumbai/why-no-mobile-connectivity-in-coastal-road-tunnel/articleshow/109549157.cms","News","DoT letter: south-bound Coastal Road tunnel has no seamless mobile connectivity; antennas due by May 15","Tunnel signal report (quote machine-verified)","S1.7; S5.4","Medium (news citing DoT)"],
 ["Indian Express (PTI): Coastal Road first accident","Indian Express / PTI","2024-04-04","https://indianexpress.com/article/cities/mumbai/mumbai-coastal-road-first-accident-car-hitting-tunnel-wall-9251957/","News (wire)","Eyewitness could not get mobile network inside the south-bound tunnel","Tunnel signal report (quote machine-verified)","S1.7; S5.4","Medium"],
 ["Lokmat Times: Coastal Road tunnel to offer cellular services","Lokmat Times","2024-05-20","https://www.lokmattimes.com/mumbai/mumbai-coastal-road-tunnel-to-offer-improved-internet-and-cellular-services-for-drivers-and-passengers-a514/","News","Services to be made operational in both tunnels by May 20 (planned, not confirmed)","Tunnel signal report (quote machine-verified)","S1.7; S5.4","Medium"],
]
GEN = "Exact article URL not recorded in research log; site homepage given. Find exact link before citing on a slide."
O_NOTES = {"Lokmat Times / Knocksense": "Superseded: exact dated reports are OS35-OS37 (S1.7). Antennas were planned May 2024; current signal unknown.", "Google India blog": GEN,
           "ResearchGate": "DOI of the review not recorded"}
O = [[f"OS{i:02d}"] + r + [ACC, next((v for k, v in O_NOTES.items() if r[0].startswith(k)), "")]
     for i, r in enumerate(O, 1)]

# ---------- 3. Datasets & APIs ----------
D_COLS = ["ID", "Name", "Provider", "URL / endpoint", "Licence / access", "Key needed",
          "What we use it for", "Feature / section", "Real or live input", "Status", "Notes"]
D = [
 ["India Hospital Directory (Living Atlas)","Esri India / NHP-MoHFW","https://livingatlas.esri.in/server/rest/services/LivingAtlas/IND_Hospital_Directory/MapServer/0","Open REST","No","Hospital names, locations, types","S1.3; S2.2","Real","Fetched 2026-12-12: 456 facilities in MMR box (48 hospital-class, incl. KEM, Sion, Nair, JJ, Rajawadi); data/sources/living_atlas_hospitals.geojson","Public facilities only (no private hospitals); most rows are health posts/PHCs; no licence text on service (shown as unknown); one name has encoding damage (stored as served)"],
 ["OpenStreetMap (Geofabrik western-zone extract)","OSM contributors / Geofabrik","https://download.geofabrik.de/asia/india/western-zone-latest.osm.pbf","ODbL 1.0","No","Roads, amenity=hospital, tunnel=yes, flood-spot coordinates","S1.1; S1.4; S1.6; S1.7","Real","Fetched 2026-12-12 (file Last-Modified 12 Dec 2026 00:21 GMT, 224.3 MB, sha256 516e09e0...); cropped to MMR box 72.77,18.89-73.20,19.35 -> 22.2 MB; verified complete","Provenance in data/sources/osm_extract.json; KEM Hospital not tagged amenity=hospital in OSM; Overpass not used (robots disallow)"],
 ["GraphHopper (self-hosted)","GraphHopper GmbH (Apache-2.0)","https://github.com/graphhopper/graphhopper","Apache-2.0","No","Routes, drive times, flood-area avoidance via custom models, turn instructions (sign + street name)","S1.2; S3.3; S3.4; S5.2","Real (computed on OSM)","Running locally: v11.1, car profile + turn restrictions, hybrid (LM) mode; 250,815 nodes / 306,610 edges","Speed (CH) mode rejects per-request custom_model, so LM is used for flood avoidance; times are free-flow. The 11.1 jar ships 49 instruction languages, none Hindi or Marathi, so the driver screen builds turn sentences in en/hi/mr from the language-neutral sign"],
 ["TomTom Traffic Flow API (flowSegmentData)","TomTom","https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json","Freemium/Evaluation","Yes (backend/.env)","Live speed vs free-flow for drive-time range","S1.10; S3.3","Real (live)","Integrated: backend/traffic.py + GET /api/traffic/flow, 2-min cache per point; live check 2026-12-12 OK; docs checked via Context7","Key only in backend/.env (SecretStr); httpx request logging silenced (it logs URLs incl. key); errors redacted; tests assert no key in output/logs"],
 ["Open-Meteo Forecast API","Open-Meteo","https://api.open-meteo.com/v1/forecast","Free, CC BY 4.0","No","Live hourly precipitation at each flood spot","S1.9; S2.3; S3.4","Real (live)","Integrated: backend/weather.py + GET /api/flood-spots/rain, 10-min cache, one request for all spots; docs checked via Context7","No tide data; model grid ~7-8 km (10 spots fall in 3 cells); hourly only over India (15-min is interpolated)"],
 ["OpenFreeMap tiles","OpenFreeMap","https://openfreemap.org","MIT styles; data ODbL (OSM)","No","Base map tiles (positron style)","S2.1","Real","Integrated","No key, no limits; attribution auto-added by MapLibre"],
 ["TITCO-I anonymised cohort","TITCO collaborators (Zenodo)","https://github.com/titco/titco-I","CC BY 4.0","No","Real patient-flow facts shown on screen","S1.11","Real (our analysis)","Analysed: sim/out_titco.json",""],
 ["BMC chronic waterlogging spots (via news) + OSM objects","MCGM / BMC (reported); OSM","data/curated/flood_spots.csv (sources OS11, OS29-OS34)","Public reports; ODbL","No","10 named flood spots, coordinates from 12 OSM objects","S1.6","Real (reported; coords from OSM)","Built: data/derived/flood_spots.geojson; 11/11 quotes machine-verified 2026-12-12","No consolidated official list (BMC ~450-500 spots). Not placed: Kurla LBS Road, Wadala Fire Station Road, Khar & Dahisar subways, Parel / Dadar station areas"],
 ["Hospital websites + BMC/DMER RTI manuals (curated capabilities)","Each hospital; MCGM; DMER","per row in data/curated/hospital_capabilities.csv (55 distinct pages)","Public pages","No","Capability evidence (cath lab, stroke, trauma, burns, NICU...) and official addresses for same-as links","S1.5; S2.2; S3.2","Real (URL + verbatim quote per value)","Curated 2026-12-12: 24 hospitals, 111 capabilities, 35 linked records; scripts/verify_curated.py found 98/111 capability quotes and 31/33 address quotes on the live pages, 0 missing","13 rows not machine-checkable (Nanavati and Fortis sites return HTTP 403 to scripts; rgmctmc.edu.in did not resolve) - quotes read by hand on 2026-12-12; one capability source is a news report (FPJ, Jogeshwari trauma CT); anything not listed is unknown"],
 ["Driver device geolocation","Browser Geolocation API","https://developer.mozilla.org/docs/Web/API/Geolocation_API","Browser","No","Live ambulance position; route progress; origin of the 60 s ETA heartbeat","S5.2; S7.1","Live input","In use (S5.2): watchPosition, high accuracy; stored as driver_position events","'unknown' if denied or unavailable; ETA falls back to the pickup point when the last position is older than 180 s"],
 ["Voice prompts (on device)","Browser Web Speech API (speechSynthesis)","https://developer.mozilla.org/docs/Web/API/SpeechSynthesis","Browser","No","Spoken turn and destination prompts in en/hi/mr","S5.3","Device output (no data)","In use (S5.3): voice chosen by language (hi-IN, mr-IN, en-IN, then any of that language)","Voices depend on the device; if none for the language, nothing is spoken and the screen says so (text stays)"],
 ["Hospital readiness / replies","Hospital screen users","n/a","n/a","No","Accept / decline / ready status","S4.2","Live human input","To build","Only readiness source in MVP"],
 ["ABDM Health Facility Registry","NHA","https://abdm.gov.in","Integrator onboarding","Yes","Not used in MVP (no live bed API)","Deck","n/a","Directory only","Future: HFR IDs"],
 ["e-RaktKosh","MoHFW","https://eraktkosh.mohfw.gov.in","Public portal","n/a","Not used in MVP (API terms unchecked)","Deck","n/a","Future",""],
 ["Road tunnels (OSM) + dated tunnel-signal reports","OSM contributors; news (OS35-OS37)","data/derived/deadzones.geojson; data/curated/tunnel_reports.csv","ODbL 1.0; public reports","No","Tunnel layer and tunnel-ahead warning","S1.7; S2.3; S5.4","Real (OSM; reports dated)","Built: 140 bores incl. Coastal Road and Eastern Freeway; 3/3 report quotes machine-verified 2026-12-12. S5.4: tunnels on a route come from GraphHopper road_environment=tunnel (>= 200 m warn), matched to this file within 40 m for name + reports; a 233 m tunnel near Haji Ali on the live route has no record here (gap)","Signal inside is always shown as unknown; Coastal Road no-signal reports are from Apr 2024 and antennas were planned May 2024"],
]
D = [[f"DS{i:02d}"] + r for i, r in enumerate(D, 1)]

# ---------- 4. Repos & tools ----------
R_COLS = ["ID", "Name", "URL", "Licence", "Role", "What we take from it", "Feature / section", "Notes"]
R = [
 ["GraphHopper","https://github.com/graphhopper/graphhopper","Apache-2.0","Building block","Routing engine","S1.2; S3.3; S3.4","v11.1 jar (sha256 8462f758...), docs checked via Context7; no Docker"],
 ["OSRM","https://github.com/Project-OSRM/osrm-backend","BSD-2","Alternative","Backup router via WSL2","S1.2","Not used"],
 ["Valhalla","https://github.com/valhalla/valhalla","check repo","Alternative","Time-dependent routing reference","Deck","Not used in MVP"],
 ["MapLibre GL JS","https://github.com/maplibre/maplibre-gl-js","BSD-3","Building block","Map rendering","S2.1","v6.22.0; docs checked via Context7 (Vite worker setWorkerUrl)"],
 ["i18next","https://github.com/i18next/i18next","MIT","Building block","Translation engine for en/hi/mr","S0.3","v27.2.12; bundled resources (works offline); docs checked via Context7"],
 ["react-i18next","https://github.com/i18next/react-i18next","MIT","Building block","useTranslation hook in React screens","S0.3","v18.0.3"],
 ["i18next-browser-languagedetector","https://github.com/i18next/i18next-browser-languageDetector","MIT","Building block","Opens in remembered choice, else the phone's language","S0.3; S7.2","v8.3.1; localStorage key sanket.lang"],
 ["Noto Sans Devanagari (fontsource)","https://github.com/notofonts/devanagari","OFL-1.1","Building block","Hindi/Marathi glyphs (Geist has none)","S0.3","@fontsource-variable/noto-sans-devanagari 5.3.2"],
 ["shadcn/ui","https://github.com/shadcn-ui/ui","MIT","Building block","UI components (style radix-nova, Lucide icons); Sheet for the ⓘ Data-sources panel","S0.2; S0.4","CLI 4.24.1; Vite install docs checked via Context7"],
 ["Vite","https://github.com/vitejs/vite","MIT","Building block","Frontend dev server + build","S0.2","v8.4.2; server.host=true for tablets on LAN"],
 ["React","https://github.com/facebook/react","MIT","Building block","UI library","S0.2","v19.3.1"],
 ["TypeScript","https://github.com/microsoft/TypeScript","Apache-2.0","Building block","Type checking","S0.2","v7.0.2 (no baseUrl; paths only)"],
 ["Tailwind CSS (+ @tailwindcss/vite)","https://github.com/tailwindlabs/tailwindcss","MIT","Building block","Styling","S0.2","v4.3.5"],
 ["React Router","https://github.com/remix-run/react-router","MIT","Building block","Declarative routing for the 6 screens","S0.2","v8.5.4; docs checked via Context7"],
 ["Radix UI","https://github.com/radix-ui/primitives","MIT","Building block","Accessible primitives under shadcn","S0.2","radix-ui 1.8.4"],
 ["Lucide icons","https://github.com/lucide-icons/lucide","ISC","Building block","Icons paired with words","S0.2","lucide-react 1.91.0"],
 ["Geist font (fontsource)","https://github.com/vercel/geist-font","OFL-1.1","Building block","Latin UI font from shadcn preset","S0.2","No Devanagari glyphs: S0.3 adds a Devanagari font for hi/mr"],
 ["FastAPI","https://github.com/fastapi/fastapi","MIT","Building block","Backend + WebSockets","S0.1; S4.1","v0.168.0; docs checked via Context7 (settings, TestClient)"],
 ["Uvicorn","https://github.com/Kludex/uvicorn","BSD-3","Building block","ASGI server for FastAPI","S0.1","v0.56.0"],
 ["pydantic-settings","https://github.com/pydantic/pydantic-settings","MIT","Building block","Load backend/.env; SecretStr keeps the TomTom key out of logs","S0.1","v2.16.4"],
 ["httpx2","https://github.com/pydantic/httpx2","BSD-3","Dev tool","Test client transport (Starlette recommends it over httpx)","S0.1","v2.18.1"],
 ["pytest","https://github.com/pytest-dev/pytest","MIT","Dev tool","Backend tests","All","v9.2.0"],
 ["pyosmium","https://github.com/osmcode/pyosmium","BSD-2","Building block","Crop OSM extract to MMR (FileProcessor + BackReferenceWriter)","S1.1","v4.4.0; docs checked via Context7. osmium.apply() with Python handler hangs at exit on Windows; FileProcessor used instead"],
 ["shapely","https://github.com/shapely/shapely","BSD-3","Building block","Geometry (dedupe)","S1.4",""],
 ["pypdf","https://github.com/py-pdf/pypdf","BSD-3","Building block","Read BMC/DMER RTI-manual PDFs to check curated quotes","S1.5","v7.3.1; docs checked via Context7 (PdfReader(BytesIO) + page.extract_text)"],
 ["httpx","https://github.com/encode/httpx","BSD-3","Building block","Fetch source pages for quote checks; later TomTom/Open-Meteo services","S1.5; S1.9; S1.10","v0.29.0; docs checked via Context7 (Client follow_redirects, timeout)"],
 ["SQLite (Python stdlib sqlite3)","https://www.sqlite.org","Public domain","Building block","App database: hospitals, capabilities, cases, events, sms_log (STRICT tables, foreign keys on)","S1.8","SQLite 3.50.4 via Python 3.13; docs checked via Context7 (PRAGMA foreign_keys per connection, UPSERT, STRICT)"],
 ["sfbrigade/bats-server (Routed)","https://github.com/sfbrigade/bats-server","AGPL-3.0","Reference","Real ringdown/pre-notification precedent","S4.2","Design reference only, no code copied"],
 ["AshutoshGitMirror/readyroute","https://github.com/AshutoshGitMirror/readyroute","see repo","Competitor (same PS)","E[TTC] baseline to beat","Deck","Reference only"],
 ["LifeRoute","https://github.com/Nitinmurali5/LifeRoute","see repo","Reference","Constrained multi-objective selection pattern","S3.5","Weights not reused"],
 ["BedLink","https://github.com/Shreyas-84524/BedLink","see repo","Reference","Acceptance check before commit","S3.5; S4.1","Weights not reused"],
 ["Ambulance-Dispatcher","https://github.com/ShreyaKorde/Ambulance-Dispatcher","see repo","Reference","Atomic bed reservation idea","S4.1","Weights not reused"],
 ["T20-BedLink","https://github.com/harshthakur61/T20-BedLink","see repo","Reference","Staleness of readiness data","S3.5",""],
 ["hospital-bed-routing-system","https://github.com/SrijanMallick/hospital-bed-routing-system","see repo","Reference","Top-1 + 2 fallbacks pattern","S3.5",""],
 ["LithkeshBalajiB/goldenroute","https://github.com/LithkeshBalajiB","see repo","Anti-pattern","Asks for Aadhaar (privacy red flag)","Deck","Shows what not to do; author profile URL (repo URL not recorded)"],
 ["Vitest","https://github.com/vitest-dev/vitest","MIT","Dev tool","Frontend component tests","S0.4","v5.1.2; jsdom env; docs checked via Context7"],
 ["Testing Library (react, jest-dom, user-event)","https://github.com/testing-library/react-testing-library","MIT","Dev tool","Accessible-role based component tests","S0.4","react 16.3.3, jest-dom 8.0.0, user-event 14.6.15"],
 ["jsdom","https://github.com/jsdom/jsdom","MIT","Dev tool","DOM for Vitest","S0.4","v31.2.0"],
 ["Playwright MCP","https://github.com/microsoft/playwright-mcp","Apache-2.0","Dev tool","Viewport tests, screenshots","S10.1",""],
 ["Chrome DevTools MCP","https://github.com/ChromeDevTools/chrome-devtools-mcp","Apache-2.0","Dev tool","Lighthouse accessibility audits","S10.2",""],
 ["Context7","https://github.com/upstash/context7","MIT","Dev tool","Current library docs","All",""],
]
R = [[f"RT{i:02d}"] + r for i, r in enumerate(R, 1)]

# ---------- 5. Legal, standards & guidelines ----------
L_COLS = ["ID", "Name", "Issuer", "Date", "URL", "Provision used", "Used for", "Feature / section", "Status", "Accessed"]
L = [
 ["Digital Personal Data Protection Act 2023, s.7(f)","Government of India","2023; Rules Nov 2025","https://www.meity.gov.in/data-protection-framework","Processing without consent for a medical emergency; purpose limitation","Privacy: case token, no name before handover, masked phones","S3.1; S4.2; S8.1","In force; core obligations ~May 2027 (MeitY framework page; section text via dpdpa.com per E2)"],
 ["Maharashtra Clinical Establishments Bill 2026, cl.10(3) (PRS brief)","PRS Legislative Research","2026-08-27","https://prsindia.org/files/bills_acts/bills_states/maharashtra/2026/State_Brief_MH_Clinical_Establishments_Bill_2026.pdf","Stabilise, then refer to a 'suitable' hospital","Legal context for ranking 'suitable' hospital","Deck","Bill, not passed"],
 ["Pt. Parmanand Katara v. Union of India","Supreme Court of India","1989-08-28","https://www.globalhealthrights.org/pt-parmandand-katara-v-union-of-india-and-ors/","Duty to give immediate medical aid","Legal context","Deck","Judgment"],
 ["Paschim Banga Khet Mazdoor Samity v. State of WB","Supreme Court of India","1996","https://indiankanoon.org/","Govt hospitals' duty to admit emergency patients","Legal context","Deck","Judgment (exact case URL not recorded; search portal given)"],
 ["ACS National Guideline for Field Triage of Injured Patients 2021","American College of Surgeons","2022-05 (released)","https://www.facs.org/quality-programs/trauma/systems/field-triage-guidelines/","High-risk -> highest-level trauma centre within regional constraints","Capability-first, lexicographic ranking","S3.2; S3.5","Current guideline"],
 ["WCAG 2.2 AA","W3C","2023","https://www.w3.org/TR/WCAG22/","Contrast, labels, target size","Accessibility","S10.2","Standard"],
 ["UN SDG targets 3.1, 3.4, 3.6, 3.8, 9.1, 11.5, 17.17, 17.18","United Nations","current","https://sdgs.un.org/goals/goal3","Target wording","Impact slide","Deck","Reference"],
 ["Cashless Treatment of Road Accident Victims Scheme 2025","MoRTH","2025-05-05","https://theprint.in/economy/govt-notifies-cashless-treatment-scheme-for-road-accident-victims-nationwide/2616815","Rs 1.5 lakh cashless","NOT used: payment removed from MVP (not in PS)","None","Excluded by decision 2026-12-12"],
]
L = [[f"LG{i:02d}"] + r + [ACC] for i, r in enumerate(L, 1)]

sheets = [
 ("research_papers", "Research papers", P_COLS, P),
 ("online_sources", "Online sources", O_COLS, O),
 ("datasets_apis", "Datasets & APIs", D_COLS, D),
 ("repos_tools", "Repos & tools", R_COLS, R),
 ("legal_standards", "Legal & standards", L_COLS, L),
]
wb = Workbook(); wb.remove(wb.active)
for fname, title, cols, rows in sheets:
    for r in rows: assert len(r) == len(cols), (fname, r[0], len(r), len(cols))
    with open(os.path.join(OUT, fname + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(cols); w.writerows(rows)
    ws = wb.create_sheet(title); ws.append(cols)
    for r in rows: ws.append(r)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F4E79")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(60, max(10, max(len(str(c.value or "")) for c in col[:30]) * 0.9))
        for c in col[1:]: c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"; ws.auto_filter.ref = ws.dimensions
    print(f"{fname}: {len(rows)} rows")
wb.save(os.path.join(OUT, "SANKET_research_sources.xlsx"))
print("xlsx saved")
