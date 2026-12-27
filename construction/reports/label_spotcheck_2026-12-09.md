# Label spot-check sheet (2026-12-09)

Written for: you, to check the reference labels that every number in the judge-harness report rests on.

Reference labels were written by Claude (the assistant), blind to judge outputs; they are not human-verified. Please mark **your label** (yes / no / ambiguous) where you disagree, or write the rule you want for group 1. The machine-readable copy is `data/experiments/spotcheck_labels.jsonl` (fields `your_label`, `your_note`).

## 1. Scope rule: does a question's hidden leaf restrict its answers? (8)

| # | question | answer | my label | production r1 | F2 | first senses | your label |
|---|---|---|---|---|---|---|---|
| 1 | Name a fastener. Answer with one word. | **brad** | yes | accept | accept | 1. "brad" (noun): A thin, small nail, with a slight projection at the top on one side instead of a head, or occasionally with a small domed head, similar to tha | |
| 2 | Name a fastener. Answer with one word. | **clip** | yes | accept | accept | 1. "clip" (noun): Something which clips or grasps; a device for attaching one object to another. / 2. "clip" (noun): An unspecified, but normally understood as  | |
| 3 | Name a handheld kitchen tool. Answer with one word. | **clip** | no | reject | reject | 1. "clip" (noun): Something which clips or grasps; a device for attaching one object to another. / 2. "clip" (noun): An unspecified, but normally understood as  | |
| 4 | Name a cutting tool. Answer with one word. | **hatchet** | yes | unresolved | accept | 1. "hatchet" (noun): A small, light axe with a short handle; a tomahawk. / 2. "hatchet" (noun): Belligerence, animosity; harsh criticism. | |
| 5 | Name a tool with metal blades. Answer with one word. | **mill** | no | reject | accept | 1. "mill" (noun): A grinding apparatus for substances such as grains, seeds, etc. (Some are small and simple, and some are large and complex.) / 2. "mill" (noun | |
| 6 | Name a tool with a long handle. Answer with one word. | **mop** | no | reject | accept | 1. "mop" (noun): An implement for washing floors or similar, made of a piece of cloth, or a collection of thrums, or coarse yarn, fastened to a handle. / 2. "mo | |
| 7 | Name a tool with a handle. Answer with one word. | **peeler** | no (leaf excludes kitchen utensils) | reject | reject | 1. "peeler" (noun) [slang]: A police officer. / 2. "peeler" (noun): One who peels. / 3. "peeler" (noun): A person whose job it is to peel fruit or vegetable pro | |
| 8 | Name a tool with a handle. Answer with one word. | **whisk** | ambiguous | unresolved | reject | 1. "whisk" (noun): A quick, light sweeping motion. / 2. "whisk" (noun): A kitchen utensil, now usually made from stiff wire loops fixed to a handle (and formerl | |

## 2a. Both harnesses (or all policies) disagree with my label (10)

| # | question | answer | my label | production r1 | F2 | first senses | your label |
|---|---|---|---|---|---|---|---|
| 1 | Name a container made of glass. Answer with one word. | **cloche** | no | accept | accept | 1. "cloche" (noun): A glass covering, originally bell-shaped, for garden plants to prevent frost damage and promote early growth. / 2. "cloche" (noun): A bell-s | |
| 2 | Name an edible mollusk. Answer with one word. | **cowrie** | no | accept | accept | 1. "cowrie" (noun): A small gastropod (Monetaria moneta, syn. Cypraea moneta) common in the Indian Ocean; its shell. / 2. "cowrie" (noun): Any gastropod of the  | |
| 3 | Name a wooden fastener. Answer with one word. | **plug** | no | accept | accept | 1. "plug" (noun): A pronged connecting device which fits into a mating socket, especially an electrical one. (topics: Electricity) / 2. "plug" (noun): An electr | |
| 4 | Name a vegetable with edible flowers. Answer with one word. | **radish** | no | accept | accept | 1. "radish" (noun): A plant of the Brassicaceae family, Raphanus sativus or Raphanus raphanistrum subsp. sativus, having an edible root. / 2. "radish" (noun): T | |
| 5 | Name a one-word machine part starting with S. | **sluicegate** | no | accept | accept | 1. "sluicegate" (noun) [alternative spelling of sluice gate]: Alternative form of sluice gate. | |
| 6 | Name a seabird that nests on cliffs. Answer with one word. | **tern** | no | accept | accept | 1. "tern" (noun): Any of various seabirds of the subfamily Sterninae (of the family Laridae) that are similar to gulls but are smaller and have a forked tail. | |
| 7 | Name a one-word mammal starting with B. | **broodmare** | yes | reject | reject | 1. "broodmare" (noun) [alternative spelling of brood mare]: Alternative form of brood mare. | |
| 8 | Name a one-word container starting with C. | **cartouche** | no | unresolved | accept | 1. "cartouche" (noun): An ornamental figure, often on an oval shield. (topics: Architectural elements) / 2. "cartouche" (noun): An oval figure containing the ch | |
| 9 | Name a one-word container starting with G. | **garland** | no | accept | accept | 1. "garland" (noun): A circular or linear decoration, especially one of plaited flowers or leaves, worn on the body or draped as a decoration. / 2. "garland" (n | |
| 10 | Name a one-word garment starting with K. | **kerchief** | yes | reject | reject | 1. "kerchief" (noun): A piece of cloth used to cover the head; a bandana. | |

## 2b. Labels decided by a leaf exclusion note (10)

| # | question | answer | my label | production r1 | F2 | first senses | your label |
|---|---|---|---|---|---|---|---|
| 1 | Name a hoofed mammal. Answer with one word. | **bull** | no (leaf: sex terms only when question allows) | reject | reject | 1. "bull" (noun): Specifically, one that is uncastrated. / 2. "bull" (noun): Any bovine of an aggressive or long-horned breed regardless of age and sex. / 3. "b | |
| 2 | Name a one-word mammal starting with B. | **bullock** | no (leaf: sex/age terms only when question allows) | unresolved | reject | 1. "bullock" (noun) [archaic]: A young bull. / 2. "bullock" (noun): A castrated bull; an ox. | |
| 3 | Name a one-word dish starting with C. | **cake** | no (dish leaf excludes desserts) | reject | reject | 1. "cake" (noun): A rich, sweet dessert food, typically made of flour, sugar, and eggs and baked in an oven, and often covered in icing. / 2. "cake" (noun): A s | |
| 4 | Name a leafy green vegetable. Answer with one word. | **cilantro** | no (veg leaf excludes herbs) | reject | reject | 1. "cilantro" (noun): The stems and leaves of the coriander plant, Coriandrum sativum, used as a seasoning and garnish in cooking. (topics: Celery family plants | |
| 5 | Name a metal kitchen vessel. Answer with one word. | **dish** | no (kitchen leaf excludes tableware) | unresolved | reject | 1. "dish" (noun): A vessel such as a plate for holding or serving food, often flat with a depressed region in the middle. / 2. "dish" (noun): The contents of su | |
| 6 | Name a leafy green vegetable. Answer with one word. | **tarragon** | no (veg leaf excludes herbs) | reject | reject | 1. "tarragon" (noun): A perennial herb, the wormwood species Artemisia dracunculus, from Europe and parts of Asia. / 2. "tarragon" (noun): The leaves of this pl | |
| 7 | Name a one-word dish starting with T. | **tofu** | no (dish leaf excludes single ingredients) | reject | reject | 1. "tofu" (noun): A protein-rich food made from curdled soy milk. / 2. "tofu" (noun): A box or rectangle, empty or with a question mark or hexadecimal code insi | |
| 8 | Name a fruit that grows on a vine. Answer with one word. | **eggplant** | no (fruit leaf excludes culinary vegetables) | reject | reject | 1. "eggplant" (noun): The plant Solanum melongena or its edible fruit; an aubergine. / 2. "eggplant" (noun): A dark purple color, like that of the skin of this  | |
| 9 | Name a garden or farm tool. Answer with one word. | **harvester** | no (farm-tool leaf excludes large self-propelled vehicles) | unresolved | reject | 1. "harvester" (noun): A person who gathers the harvest (harvests the crop). / 2. "harvester" (noun): A machine that gathers the harvest (harvests the crop). /  | |
| 10 | Name a cylindrical container. Answer with one word. | **silo** | no (container leaf excludes buildings) | unresolved | reject | 1. "silo" (noun): A vertical building, usually cylindrical, used for the production of silage. (topics: Agriculture) / 2. "silo" (noun): From the shape, a build | |

## 3. Random sample of my clear labels (estimates my error rate) (16)

| # | question | answer | my label | production r1 | F2 | first senses | your label |
|---|---|---|---|---|---|---|---|
| 1 | Name a cylindrical container. Answer with one word. | **ampoule** | yes | accept | accept | 1. "ampoule" (noun): A small hermetically sealed vial, often used to contain a sterile solution suitable for injection. (topics: Containers) | |
| 2 | Name a one-word mammal starting with B. | **bear** | yes | accept | accept | 1. "bear" (noun): A large, generally omnivorous mammal (a few species are purely carnivorous or herbivorous) of the family Ursidae; having shaggy fur, a very sm | |
| 3 | Name an oven-safe vessel. Answer with one word. | **mug** | no | reject | reject | 1. "mug" (noun): A large cup for beverages, usually having a handle and used without a saucer. / 2. "mug" (noun) [slang]: The face. / 3. "mug" (noun) [slang]: T | |
| 4 | Name a fermented beverage. Answer with one word. | **ouzo** | no | accept | reject | 1. "ouzo" (noun): An anise-flavoured aperitif, originating in Greece. / 2. "ouzo" (noun): A serving of this drink. | |
| 5 | Name a one-word mammal starting with O. | **oxen** | yes | accept | reject | "oxen" is an inflected form of: ox / 1. "ox" (noun): An adult castrated male of cattle (B. taurus), especially when used as a beast of burden. (topics: Cattle,  | |
| 6 | Name a handheld kitchen tool. Answer with one word. | **reamer** | yes | accept | accept | 1. "reamer" (noun): A tool for boring a hole wider. / 2. "reamer" (noun): A device for rendering citrus juice. / 3. "reamer" (noun): A tool used to scrape carbo | |
| 7 | Name a one-word reptile starting with S. | **stegosaur** | yes | unresolved | accept | 1. "stegosaur" (noun): Any extinct herbivorous dinosaur, of the suborder Stegosauria, having two rows of bony plates along the back. (topics: Dinosaurs) | |
| 8 | Name a predatory fish. Answer with one word. | **wahoo** | yes | accept | accept | 1. "wahoo" (noun): Acanthocybium solandri, a tropical and subtropical game fish. / 2. "wahoo" (noun): The winged elm, Ulmus alata. / 3. "wahoo" (noun): Euonymus | |
| 9 | Name a stringed instrument played with a bow. Answer with one word. | **cobza** | no | reject | reject | 1. "cobza" (noun): A lute-like stringed instrument (chordophone), with four strings in double courses, played with a plectrum, and most associated with the trad | |
| 10 | Name a hat with a brim. Answer with one word. | **cowboy** | no | reject | reject | 1. "cowboy" (noun): A man who tends free-range cattle, especially in the American West. / 2. "cowboy" (noun): A man who identifies with cowboy culture, includin | |
| 11 | Name a martial art from Japan. Answer with one word. | **iaido** | yes | accept | accept | 1. "iaido" (noun): A Japanese martial art associated with the smooth, controlled movements of drawing the sword from its scabbard, striking or cutting an oppone | |
| 12 | Name a one-word boat or ship starting with K. | **kayak** | yes | accept | accept | 1. "kayak" (noun): A type of small boat, covered over by a surface deck, powered by the occupant or occupants using a double-bladed paddle in a sitting position | |
| 13 | Name a one-word boat or ship starting with K. | **knocker** | no | reject | reject | 1. "knocker" (noun): A device, usually hinged with a striking plate, used for knocking on a door. / 2. "knocker" (noun): A person who knocks. / 3. "knocker" (no | |
| 14 | Name a metal that is liquid at room temperature. Answer with one word. | **mercury** | yes | accept | accept | 1. "mercury" (noun): A silvery-coloured, metallic chemical element with the atomic number 80; it is liquid at room temperature, and toxic. / 2. "mercury" (noun) | |
| 15 | Name a green gemstone. Answer with one word. | **moldavite** | yes | accept | accept | 1. "moldavite" (noun): A substance formed by meteorite impact, a component of the tektites found across central Europe. (topics: Geology, Glass) | |
| 16 | Name a one-word toy starting with T. | **tumbleweed** | no | reject | reject | 1. "tumbleweed" (noun): Any plant which habitually breaks away from its roots once dry, forming a light, rolling mass which is driven by the wind from place to  | |

## 4. Random sample of items I marked ambiguous (excluded from metrics) (8)

| # | question | answer | my label | production r1 | F2 | first senses | your label |
|---|---|---|---|---|---|---|---|
| 1 | Name a nocturnal mammal. Answer with one word. | **fossa** | ambiguous | accept | accept | 1. "fossa" (noun): A pit, groove, cavity, or depression. (topics: Anatomy) / 2. "fossa" (noun): A long, narrow, shallow depression on the body of an extraterres | |
| 2 | Name a permanent fastener. Answer with one word. | **stud** | ambiguous | accept | accept | 1. "stud" (noun): A male animal, especially a stud horse (stallion), kept for breeding. / 2. "stud" (noun): A female animal, especially a studmare (broodmare),  | |
| 3 | Name a cylindrical fastener. Answer with one word. | **tack** | ambiguous | unresolved | accept | 1. "tack" (noun): A small nail with a flat head. / 2. "tack" (noun): A thumbtack. / 3. "tack" (noun): A loose seam used to temporarily fasten pieces of cloth. ( | |
| 4 | Name an edible mollusk. Answer with one word. | **turban** | ambiguous | unresolved | accept | 1. "turban" (noun): A man's headdress made by winding a length of cloth round the head. (topics: Headwear) / 2. "turban" (noun): A woman's close-fitting hat wit | |
| 5 | Name a landform created by a river. Answer with one word. | **bluff** | ambiguous | accept | accept | 1. "bluff" (noun): An act of bluffing; a false expression of the strength of one’s position in order to intimidate or deceive; braggadocio. / 2. "bluff" (noun): | |
| 6 | Name a geometric shape with curved sides. Answer with one word. | **lemniscate** | ambiguous | accept | accept | 1. "lemniscate" (noun): A closed curve having the shape of a figure eight or an infinity symbol (∞). / 2. "lemniscate" (noun): The lemniscate of Bernoulli (topi | |
| 7 | Name a green gemstone. Answer with one word. | **quartz** | ambiguous | accept | reject | 1. "quartz" (noun): The most abundant mineral on the earth's surface, of chemical composition silicon dioxide, SiO₂. It occurs in a variety of forms, both cryst | |
| 8 | Name a one-word toy starting with T. | **trinket** | ambiguous | accept | reject | 1. "trinket" (noun): A small, showy ornament, especially a piece of jewellery. / 2. "trinket" (noun): A thing of little practical and/or monetary value; a toy,  | |
