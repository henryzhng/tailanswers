# Taxonomy v0.1: review sheet

Draft for owner review before any question generation beyond the 3-domain slice.
The machine-readable file is `taxonomy_v0.1.json`; the tables below are generated from it and the WordNet inventories.

## What changed from the outline

- **12 domains × 8 leaves = 96 leaves**, each with a definition, exclusions, the noun used in templated questions, WordNet anchor senses, example properties, and an overlap group.
- **Replaced or narrowed leaves** whose answer spaces were too small or too vague to judge objectively:
  - Plants: "mosses" → vines and climbing plants.
  - Earth: "cloud types" merged into weather; "geological features" → natural hazards; added coastal, glacial, and soils and sediments.
  - Materials: "ceramics" → construction and ceramic materials.
  - Science: "mathematical objects" → geometric shapes; added diseases.
  - Tools: added medical instruments and weapons.
  - Arts: "music terminology" → musical forms; added figures of speech.
  - Sports: added card games, board games and toys.
  - Occupations: added legal and religious roles.
- **Overlap groups** tie leaves whose answers overlap, so they always land in the same split: herbs ↔ spices, fibers ↔ fabrics, minerals ↔ gems, rocks ↔ soils, all clothing leaves, all building leaves, all vehicle leaves.

## Decisions for the owner

1. **Weapons (TOL.WPN):** a rich, unambiguous answer space (halberd, glaive, arquebus). Keep it, or replace it with something else?
2. **Place-named foods (FOD.CHS cheeses):** names like gouda and brie come from places. Proposed rule: accept when the word is in standard use as a lowercase common noun for the food. WordNet capitalizes many of these (Gouda, Brie).
3. **Closed sets (MAT.MET metals):** about 90 elements and no open tail beyond that. Keep it as a deliberately closed leaf, or drop it?
4. **Thin leaves** (fewer than 40 inventory words: amphibians, crustaceans, ferns, cheeses, glacial features, coastal features, alloys, bedding, martial arts, board games, maritime roles). Most will only support a plain "Name a ..." question, or may fail the gates. Keep them as tests of the gates, or replace them now?
5. **Unseen-domain test split:** which two domains to withhold. Suggestion: pick two that differ in kind, e.g. Arts and language (abstract terms) and Built environment and transport (artifacts).

## Known measurement issues (to track in reports)

- **Homographs:** Zipf counts every sense of a spelling. Rare senses with common spellings score as common: "hero" and "sub" as dishes, "swift" and "knot" as birds, and "takin", which wordfreq merges with the colloquial "takin'" (Zipf 3.2).
- **Proper-name inflation:** "partizan" (a weapon, Zipf 3.8) is inflated by the Partizan Belgrade football club.
- **WordNet inventories are candidate pools, not answer keys:** they contain errors such as "pacesetter" under mammals, and they omit many valid words.

## Leaves by domain

Inventory = single-word lowercase WordNet nouns under the leaf's anchors (noisy; the judges filter). Rare = Zipf ≤ 3, common = Zipf > 3. Letters = initial letters with ≥ 8 inventory words, ≥ 3 rare and ≥ 2 common.

### ANI: Animals

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| ANI.MAM Mammals | mammal | Any mammal species or well-known group of mammals, wild or domestic, living or recently extinct. | 716 (373 / 180) | abcdefghjklmnoprstw |  |
| ANI.BRD Birds | bird | Any bird species or well-known group of birds, wild or domestic, living or recently extinct. | 529 (311 / 99) | abcdefghklmoprstw |  |
| ANI.FSH Fish | fish | Any fish (bony, cartilaginous or jawless) species or well-known group of fish. | 439 (227 / 51) | bcdghlmprstw |  |
| ANI.REP Reptiles | reptile | Any reptile: snakes, lizards, turtles and tortoises, crocodilians, tuatara, and extinct reptiles commonly named as such. | 170 (80 / 24) | acdst | overlap group: herps |
| ANI.AMP Amphibians | amphibian | Any amphibian: frogs, toads, salamanders, newts, caecilians. | 32 (14 / 4) | - | Small answer space; likely supports only category-only questions.; overlap group: herps |
| ANI.INS Insects | insect | Any insect species or well-known group of insects, including larval names (e.g. maggot). | 245 (102 / 38) | abcdhms |  |
| ANI.MOL Mollusks | mollusk | Any mollusk: snails, slugs, bivalves, cephalopods, chitons and related groups. | 64 (39 / 7) | - | overlap group: shellfish |
| ANI.CRU Crustaceans | crustacean | Any crustacean: crabs, lobsters, shrimps, barnacles, krill, woodlice and related groups. | 31 (15 / 7) | c | overlap group: shellfish |

### PLT: Plants and fungi

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| PLT.TRE Trees | tree | A kind of tree: a woody perennial plant usually with a single main trunk. | 450 (200 / 69) | abcdghlmps | overlap group: woody_plants |
| PLT.SHR Shrubs | shrub | A kind of shrub or bush: a woody plant smaller than a tree, usually with several stems. | 412 (179 / 41) | abcdehjlmpt | overlap group: woody_plants |
| PLT.GRS Grasses, sedges and cereals | grass | A grass, sedge, rush or cereal plant. | 100 (44 / 19) | bc |  |
| PLT.HRB Herbs (culinary and medicinal) | herb | A plant valued for flavoring, scent or medicinal use, such as the culinary herbs. | 35 (21 / 12) | c | Overlaps FOD.CND (spices); must share a split with it.; overlap group: herbs_spices |
| PLT.FRN Ferns and fern allies | fern | A fern or fern ally (horsetails, clubmosses, quillworts). | 29 (7 / 1) | - | Few one-word common names; may support only category-only questions or fail the gates. |
| PLT.VIN Vines and climbing plants | vine or climbing plant | A plant that climbs, trails or twines, such as ivy, wisteria or clematis. | 113 (57 / 23) | bcmps | Replaces 'mosses', which has too few one-word common names. |
| PLT.FLW Flowering ornamental plants | flower | A plant grown mainly for its flowers. | 169 (79 / 14) | cmps |  |
| PLT.FUN Fungi | fungus | A fungus, including mushrooms, molds, yeasts, rusts and smuts. | 62 (27 / 6) | m |  |

### FOD: Food and drink

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| FOD.FRU Fruits | fruit | A fruit eaten as food, in the culinary sense. | 166 (90 / 34) | abcglmp | overlap group: produce |
| FOD.VEG Vegetables | vegetable | A vegetable in the culinary sense: a plant part eaten as a savory food. | 117 (59 / 47) | cps | overlap group: produce |
| FOD.CHS Cheeses | cheese | A kind of cheese. | 9 (5 / 3) | - | Many cheeses are named after places (gouda, brie). Needs a rule: accepted when the name is in standard use as a lowercase common noun for the cheese. |
| FOD.BRD Breads and baked goods | bread or baked good | A kind of bread, roll, flatbread, pastry, cake or other baked item. | 142 (86 / 35) | bcpt | overlap group: baked_sweets |
| FOD.DES Desserts and confectionery | dessert or sweet | A dessert, confection or sweet. | 98 (57 / 32) | cmps | overlap group: baked_sweets |
| FOD.DSH Savory dishes | dish | A named prepared savory dish, such as a stew, soup or casserole type. | 182 (115 / 46) | bchlpst |  |
| FOD.CND Condiments, sauces and spices | condiment, sauce or spice | A condiment, sauce, dressing or spice used to flavor food. | 68 (37 / 24) | cm | overlap group: herbs_spices |
| FOD.BEV Beverages | drink | A beverage, alcoholic or non-alcoholic. | 188 (90 / 84) | abcglmprs |  |

### ERT: Earth and environment

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| ERT.LND Landforms | landform | A natural landform or terrain feature on land (hills, valleys, plateaus, canyons). | 201 (85 / 110) | acdfghlmprst | overlap group: landforms |
| ERT.CST Coastal features | coastal feature | A natural feature of coasts and shorelines (spits, coves, atolls, estuaries). | 21 (11 / 10) | - | overlap group: landforms |
| ERT.GLC Glacial and ice features | glacial or ice feature | A landform or ice feature made by glaciers or ice (moraines, eskers, crevasses, icebergs). | 5 (3 / 2) | - | WordNet coverage is thin here; inventory will lean on LLM explorers.; overlap group: landforms |
| ERT.WAT Bodies of water and watercourses | body of water | A natural or artificial body of water or watercourse (lakes, ponds, creeks, canals). | 74 (25 / 46) | bfr |  |
| ERT.WTH Weather, atmospheric phenomena and clouds | weather phenomenon | A weather event, atmospheric phenomenon, wind type, form of precipitation or cloud type. | 174 (83 / 75) | abcdfstw | Absorbs 'cloud types', which has too few common one-word answers to pass the frequency-spread gate on its own. |
| ERT.ECO Ecosystems, biomes and habitats | ecosystem or habitat | A type of ecosystem, biome or natural habitat (tundra, savanna, marsh, reef). | 38 (16 / 22) | - |  |
| ERT.SED Soils and sediments | soil or sediment | A type of soil, sediment or loose deposit (loam, silt, loess, marl). | 46 (27 / 13) | - | overlap group: rocks_soils |
| ERT.HAZ Natural hazards and disasters | natural disaster | A kind of natural hazard or disaster (earthquake, avalanche, lahar, tsunami). | 27 (10 / 10) | - | Replaces the generic 'geological features', which overlapped landforms. |

### MAT: Materials and substances

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| MAT.MIN Minerals | mineral | A naturally occurring mineral species or well-known mineral group. | 266 (162 / 18) | acos | overlap group: minerals_gems |
| MAT.GEM Gemstones | gemstone | A mineral or organic material cut or polished as a gem. | 56 (35 / 13) | a | overlap group: minerals_gems |
| MAT.ROC Rocks | rock | A kind of rock (igneous, sedimentary or metamorphic). | 69 (43 / 16) | gs | overlap group: rocks_soils |
| MAT.MET Metals | metal | A metallic chemical element. | 91 (58 / 27) | cpst | Closed set of about 90 elements; the open-set principle is weaker here.; overlap group: metals |
| MAT.ALY Alloys | alloy | A named metal alloy (bronze, pewter, electrum). | 22 (8 / 6) | - | overlap group: metals |
| MAT.BLD Construction and ceramic materials | building material | A material used in construction, masonry or ceramics (concrete, stucco, terracotta, porcelain). | 112 (51 / 47) | cfls |  |
| MAT.PLY Plastics, resins and polymers | plastic or polymer | A plastic, synthetic or natural resin, rubber or other polymer material. | 74 (48 / 10) | a |  |
| MAT.FIB Fibers | fiber | A natural or synthetic fiber used for textiles, rope or paper (jute, sisal, nylon). | 59 (31 / 18) | - | overlap group: textiles |

### SCI: Science and mathematics

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| SCI.ANA Anatomy | part of the human body | A named part of the human body: organ, bone, muscle, gland, vessel or region. | 1198 (644 / 355) | abcdefghiklmnoprstuvw | overlap group: biology |
| SCI.CEL Cells and cell structures | cell type or cell structure | A type of cell or a structure inside or on a cell (neuron, ribosome, cilium). | 108 (48 / 11) | n | overlap group: biology |
| SCI.MIC Microorganisms | microorganism | A microorganism or well-known microbial group (bacteria, protists, microscopic algae), named by a common noun. | 225 (115 / 15) | absv | overlap group: biology |
| SCI.CHM Chemical compounds | chemical compound | A named chemical compound or common chemical substance (ammonia, benzene, glucose). | 879 (562 / 118) | abcdefghklmnoprst |  |
| SCI.AST Astronomical objects | type of astronomical object | A kind of astronomical object or phenomenon (comet, quasar, nebula), not a named individual body. | 20 (9 / 11) | - |  |
| SCI.GEO Geometric shapes | geometric shape | A named geometric figure or solid (rhombus, nonagon, torus). | 208 (93 / 97) | cdhiprst | Narrows 'mathematical objects', which is too vague to judge objectively. |
| SCI.UNT Units of measurement | unit of measurement | A named unit of measurement, including historical and non-SI units. | 555 (213 / 199) | abcdefghklmnprst |  |
| SCI.DIS Diseases and medical conditions | disease or medical condition | A named disease, disorder or medical condition (measles, gout, rickets). | 520 (260 / 78) | abcdefghilmprst | Added in place of a separate 'mathematical objects' leaf. |

### TOL: Tools and machines

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| TOL.HND Hand tools | hand tool | A tool held and operated by hand, powered or unpowered. | 86 (44 / 26) | bps |  |
| TOL.MSR Measuring instruments | measuring instrument | An instrument for measuring a physical quantity (barometer, caliper, hygrometer). | 176 (95 / 24) | bmrst |  |
| TOL.FST Fasteners | fastener | A device that joins or holds things together (rivet, dowel, grommet, toggle). | 91 (39 / 40) | bcls |  |
| TOL.KIT Kitchen implements | kitchen utensil | A utensil, tool or vessel used to prepare or cook food (whisk, colander, mandoline). | 54 (30 / 18) | s | overlap group: kitchen_table |
| TOL.MPT Machine parts | machine part | A mechanical component of a machine or engine (cam, piston, sprocket, flywheel). | 244 (91 / 136) | acdfghpstw |  |
| TOL.AGR Garden and farm tools | garden or farm tool | A tool or implement used in gardening or farming (hoe, scythe, harrow, dibble). | 13 (7 / 6) | - |  |
| TOL.MED Medical and surgical instruments | medical instrument | An instrument used in medicine, surgery or dentistry (scalpel, forceps, speculum). | 53 (29 / 6) | - | Added; the outline's list had seven tool leaves. |
| TOL.WPN Weapons | weapon | A kind of hand-held or historical weapon (rapier, halberd, crossbow, trebuchet). | 131 (54 / 59) | abcfps | Added. Drop it if weapons are an unwanted category. |

### BLT: Built environment and transport

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| BLT.ARC Architectural elements | architectural element | A structural or decorative element of a building (lintel, cornice, buttress, gable). | 186 (88 / 85) | bcdfhrst | overlap group: buildings |
| BLT.DWL Dwellings and shelters | type of dwelling | A kind of house, dwelling or shelter (yurt, bungalow, igloo, chalet). | 94 (46 / 44) | chm | overlap group: buildings |
| BLT.BLD Non-residential buildings and structures | type of building | A kind of non-residential building or structure (silo, pagoda, granary, lighthouse). | 208 (104 / 88) | abcglmprst | overlap group: buildings |
| BLT.RMS Rooms | room | A kind of room or interior space (pantry, scullery, vestibule, attic). | 151 (74 / 71) | bcdlpst | overlap group: buildings |
| BLT.RTE Roads, routes and paths | road, route or path | A kind of road, street, path or route (avenue, boulevard, causeway, towpath). | 56 (21 / 32) | cs |  |
| BLT.VEH Land vehicles | land vehicle | A kind of land vehicle, motorized or not (sedan, tram, rickshaw, landau). | 183 (87 / 78) | bchlmrst | overlap group: vehicles |
| BLT.AIR Aircraft | aircraft | A kind of aircraft (biplane, glider, airship, autogyro). | 46 (28 / 14) | a | overlap group: vehicles |
| BLT.WCR Watercraft | boat or ship | A kind of boat, ship or other watercraft (ketch, dhow, sampan, galleon). | 140 (79 / 55) | bcdfpst | overlap group: vehicles |

### HOU: Household and clothing

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| HOU.GAR Garments | garment | An article of clothing worn on the body (tunic, kimono, cardigan, sarong). | 278 (154 / 94) | bcdlmpstuw | overlap group: clothing |
| HOU.HED Headwear | type of hat or headwear | A hat, cap, hood or other headwear (fedora, beret, turban, bonnet). | 88 (58 / 16) | bct | overlap group: clothing |
| HOU.FTW Footwear | type of footwear | A kind of shoe, boot, sandal or other footwear (moccasin, clog, espadrille). | 77 (46 / 21) | s | Moderate answer space; letter questions may be thin.; overlap group: clothing |
| HOU.JWL Jewelry and accessories | piece of jewelry | A kind of jewelry or personal ornament (brooch, anklet, torc, tiara). | 41 (12 / 24) | bs | overlap group: clothing |
| HOU.FUR Furniture | piece of furniture | A kind of furniture (ottoman, armoire, credenza, settee). | 111 (42 / 58) | bcst |  |
| HOU.BED Bedding and linens | item of bedding or household linen | An item of bedding or household linen (duvet, bolster, counterpane, doily). | 36 (19 / 16) | - | Small answer space. |
| HOU.TAB Tableware and drinking vessels | item of tableware | An item used for serving, eating or drinking at table (tureen, goblet, ramekin, tankard). | 57 (24 / 24) | c | overlap group: kitchen_table |
| HOU.FAB Fabrics and textiles | fabric | A kind of woven, knitted or felted fabric (chiffon, tweed, gingham, muslin). | 280 (162 / 87) | cdfhlmnprstw | overlap group: textiles |

### ART: Arts and language

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| ART.INS Musical instruments | musical instrument | A musical instrument (bassoon, sitar, marimba, theremin). | 154 (92 / 43) | bchpstv | overlap group: music |
| ART.DNC Dances | dance | A named dance or dance style (waltz, tango, polka, hornpipe). | 66 (45 / 18) | s | overlap group: music |
| ART.TEC Art techniques and media | art technique or medium | A visual-art technique, process or medium (fresco, etching, gouache, collage). | 65 (29 / 28) | - |  |
| ART.LIT Literary genres and forms | literary genre or form | A genre or prose form of literature (novella, fable, satire, memoir). | 37 (12 / 21) | - | overlap group: literature |
| ART.POE Poetic forms | poetic form | A named form or type of poem or stanza (sonnet, villanelle, haiku, ode). | 37 (13 / 17) | - | overlap group: literature |
| ART.LNG Grammatical and linguistic terms | linguistic term | A technical term of grammar or linguistics naming a unit or category (morpheme, diphthong, gerund). | 243 (114 / 93) | acdhlmprst | Fuzzy boundary; the critic should reject vague questions here.; overlap group: language |
| ART.MUS Musical forms and compositions | type of musical composition | A named musical form or type of composition (fugue, sonata, nocturne, toccata). | 127 (69 / 49) | abcdps | Narrows 'music terminology', which is too broad to judge objectively.; overlap group: music |
| ART.RHT Figures of speech | figure of speech | A named rhetorical device or figure of speech (simile, litotes, zeugma). | 66 (22 / 9) | - | Added; replaces the overlap between 'linguistic terms' and 'literary genres'.; overlap group: language |

### SPT: Sports and games

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| SPT.SPO Sports | sport | A sport or athletic activity (lacrosse, curling, fencing). | 122 (37 / 72) | bcprs |  |
| SPT.MAR Martial arts and combat sports | martial art | A martial art or combat sport (judo, kendo, capoeira, savate). | 11 (8 / 2) | - | Moderate answer space.; overlap group: combat |
| SPT.EQP Sports equipment | piece of sports equipment | Equipment used to play a sport (shuttlecock, puck, javelin, stirrup). | 116 (23 / 83) | ct |  |
| SPT.MOV Moves and maneuvers | named move or maneuver in a sport or game | A named move, technique, jump or maneuver in a sport or game (axel, gambit, slalom, suplex). | 108 (27 / 76) | cs | Heterogeneous; best used with a property naming the sport.; overlap group: combat |
| SPT.CRD Card games | card game | A card game (cribbage, canasta, euchre, solitaire). | 43 (17 / 24) | cp | overlap group: tabletop |
| SPT.BRD Board and tabletop games | board game | A traditional board or tabletop game (chess, backgammon, mancala, go). | 20 (8 / 7) | - | Many famous games are trademarks; the answer space of common nouns is small.; overlap group: tabletop |
| SPT.POS Playing positions | playing position in a team sport | A named position or role in a team sport (goalkeeper, quarterback, libero, hooker). | 100 (34 / 59) | bcps |  |
| SPT.TOY Toys | toy | A kind of toy or plaything (kite, whirligig, kaleidoscope, marionette). | 39 (18 / 17) | s |  |

### OCC: Occupations and roles

| Leaf | Question noun | Definition | Inventory (rare / common) | Letters | Notes |
|---|---|---|---|---|---|
| OCC.TRD Skilled trades and crafts | skilled trade or craftsperson | A person in a skilled manual trade or craft (cooper, farrier, glazier, wheelwright). | 460 (252 / 137) | abcdefghlmoprstvw |  |
| OCC.HLT Healthcare roles | healthcare worker | A person whose job is in healthcare (midwife, podiatrist, anesthetist). | 96 (51 / 27) | p |  |
| OCC.SCI Scientists | kind of scientist | A scientist named by field (entomologist, seismologist, botanist). | 129 (68 / 15) | ap |  |
| OCC.CRE Creative and performing roles | creative or performing artist | A person in a creative or performing role (sculptor, choreographer, puppeteer). | 320 (187 / 84) | abcdghmprsv |  |
| OCC.MAR Maritime roles | maritime job or role | A job or rank aboard ships or in seafaring (boatswain, coxswain, purser, helmsman). | 29 (17 / 10) | - |  |
| OCC.AGR Agricultural roles | agricultural job | A job in farming, herding, forestry or fishing (shepherd, drover, vintner, forester). | 43 (30 / 6) | - |  |
| OCC.LAW Legal and governmental roles | legal or governmental role | A legal, judicial or governmental office or role (magistrate, bailiff, notary, alderman). | 99 (47 / 41) | acps |  |
| OCC.REL Religious roles | religious role or office | A religious office, clergy rank or religious role (abbot, imam, deacon, cantor). | 101 (48 / 40) | acdp |  |
