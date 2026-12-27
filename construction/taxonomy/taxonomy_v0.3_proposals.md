# Taxonomy v0.3: proposals for your sign-off

**Status: proposal (2026-12-09).** Nothing is applied: `taxonomy_v0.2.json` is unchanged, and v0.3 will be written only after you sign off.

**Why:** under the "question text is the contract" decision (`reports/spec_contract_2026-12-09.md`), a broad question is just "Name a [one-word] *question noun* [letter/length constraint]". The judge sees only that text. So each leaf's `question_noun`, read plainly, must cover exactly the leaf's answers.

**Three signals were combined:**
- **Manual drift classification** of the pilot questions: done before any critic ran.
- **v4 judge** (question text only): its new false accepts on dev.
- **Draft critic:** Qwen's `self_contained` flags. Gemma's flags are too noisy to use.

## Rules applied to every leaf

1. **Definitions and exclusion notes stay in the taxonomy, but only steer generation** (proposer, critic). Judges never see them.
2. **Partition exclusions:** an exclusion that removes things the noun plainly covers ("tableware" from "container") either goes away, with the leaves joined in an `overlap_group`, or the noun is narrowed.
   - Prefer the overlap when it is natural and a group already exists. Overlapping leaves must land in the same split.
   - Narrow the noun when the leaves are meant to be distinct and a plain, precise noun exists.
3. **"Unless the question allows them" notes are dropped everywhere.** There is no hidden allowance any more; the plain reading decides.
4. **Vague nouns get a precise replacement.** These are nouns whose loose dictionary reading admits much more than the leaf ("dish" = "a type of prepared food").
5. **Definitions broader than the noun get narrowed to match the noun,** or the noun is widened.

## Proposed changes

### Clear (evidence from at least two signals, or obvious)

| Leaf | Now | Proposal | Evidence / reason |
|---|---|---|---|
| TOL.CON | "container"; excludes tableware, kitchen utensils | **keep "container"; drop the tableware and kitchen-utensil exclusions; TOL.CON is already in `overlap_group` kitchen_table** with TOL.KIT and HOU.TAB | A cup, jug or pot plainly is a container. All 14 broad container questions drift (manual; critic). Narrowing to "storage container" would also lose ewer and amphora, the leaf's own examples. |
| TOL.MPT | "machine part"; excludes electronic components | **"mechanical part"** | v4 accepted anchor, hasp, transistor, post and hammerhead. Qwen's critic flagged 13 "machine part" questions (chip, capacitor, sensor). I had missed this one. |
| FOD.DSH | "dish"; definition: named savory dish; excludes desserts, single ingredients | **"savory dish"** | v4 accepted bun, popcorn, biscuit, baguette, crumpet and tofu ("dish" = any prepared food, and also a plate). Gemma's critic flagged the dessert conflict. "savory" removes desserts and the plate sense, though a test is needed: is popcorn a "savory dish"? |
| MAT.MET | "metal"; excludes alloys | **"metallic element"** | Steel and bronze are plainly metals. The leaf is meant to be distinct from MAT.ALY. |
| ERT.LND | "landform"; excludes coastal and glacial features | **keep; drop the coastal/glacial exclusion** (`overlap_group` landforms exists); keep "bodies of water" as guidance | Delta, dune and moraine plainly are landforms. The OOD river question drifted (delta, oxbow). |
| BLT.BLD | "type of building"; excludes dwellings | **keep; drop the dwellings exclusion** (`overlap_group` buildings exists) | A bungalow plainly is a type of building. |
| ART.LIT | "literary genre or form"; excludes poetic forms | **keep; drop the exclusion** (`overlap_group` literature exists) | A sonnet plainly is a literary form. |
| PLT.FLW | "flower"; odd note about trees and shrubs "when the question names them" | **keep; drop the note; add `overlap_group` woody_plants** | Rose, azalea and magnolia are plainly flowers. |
| TOL.MED narrow questions | — | proposer rule (keep the noun) | "instrument used to inject fluid" admits pipette and baster (Qwen's critic). |

### Marginal (one signal or judgement only; your call)

| Leaf | Now | Proposal | Reason |
|---|---|---|---|
| TOL.KIT | "kitchen utensil"; excludes tableware for eating | "cooking utensil" | "Kitchen utensil" can include forks and spoons; "cooking utensil" plainly doesn't. It matches the definition (prepare or cook food). |
| TOL.HND | "hand tool"; "powered or unpowered"; excludes kitchen and medical | keep the noun; drop the exclusions; define as tools worked by hand, powered ones being an edge | Plainly, "hand tool" rarely means a whisk or a scalpel. The definition's "powered" is broader than the noun. |
| PLT.GRS | "grass"; definition includes sedges and rushes | "grass, sedge or rush" | The definition is broader than the noun: a sedge isn't plainly a grass. |
| PLT.FRN | "fern"; definition includes clubmosses and quillworts | keep the noun; narrow the definition to ferns, horsetails included | A clubmoss isn't plainly a fern. |
| OCC.HLT | "healthcare worker"; excludes non-clinical staff unless allowed | "healthcare professional" | "Healthcare worker" plainly includes porters (OOD item: assistant). |
| OCC.AGR | "agricultural job"; definition includes forestry and fishing | "job in farming, forestry or fishing" | The definition is broader than the noun. |
| ERT.CST | "coastal feature"; excludes man-made harbor structures | "natural coastal feature" | A pier or lighthouse plainly is a coastal feature. |
| MAT.FIB | "fiber" | "textile fiber" | Plain "fiber" includes dietary fiber (bran). The definition also covers rope and paper fibers, which are close enough. |
| ART.LNG | "linguistic term"; excludes figures of speech | keep; drop the exclusion (`overlap_group` language exists) | A simile is arguably a linguistic term. The noun is broad; it could be narrowed later. |
| HOU.GAR | "garment"; excludes headwear, footwear, jewelry | keep; drop the exclusion as a judging rule (the plain reading already excludes most) | Edge cases only (kepi). |
| TOL.AGR, TOL.MED, PLT.FUN, ART.DNC, ART.POE, ART.MUS, OCC.LAW | "unless the question allows them" notes | drop the allowance (rule 3); keep the exclusion as generation guidance | No hidden allowances any more. |

### Decided (2026-12-09)

| Leaves | Decision | Change |
|---|---|---|
| FOD.FRU, FOD.VEG, PLT.HRB, MAT.MIN | Either common reading counts (owner) | Drop the sense notes (culinary vs botanical, "botanical sense of herb"); keep the nouns. Watch in validation whether judges take rare technical readings (botanical "herb"). |
| ANI.MAM (and any animal leaf) | Age, sex, life-stage and role terms count (assistant, delegated) | Drop the age/sex note from ANI.MAM. Derived forms such as lioness are a scoring question, to be measured first. |

## Unchanged

The other 65 leaves (96 minus the 31 above) have nouns whose plain reading matches the leaf; any exclusions on them only restate the plain reading, such as "Shellfish" for fish or "Reptiles" for amphibians. Brand and proper-name exclusions are covered by the global common-noun rule.

## Narrow questions

Narrow questions are fixed by the proposer (`prompts/propose_questions_v2.txt`), not the taxonomy:
- the phrase keeps the category noun;
- the property must define the kind and must narrow the category.

Qwen's critic catches 71% of the clear drift as a backstop.

## Amendment v0.3.1: proposal after the dry run (2026-12-09)

**Evidence:**
- The questions-only dry run (`data/runs/dryq-v0.3`; ANI, FOD, TOL, ERT, OCC).
- A leaf-level audit: critic v3 run once on "Name a *noun*." for all 96 leaves (`data/experiments/spec-contract/leaf_audit_0.3.jsonl`).
- I reviewed every leaf by hand. The critic's outside examples were only pointers: most were wrong (glacier outside "ice feature", clay outside "sediment", brick outside "building material", carpenter outside "skilled trade") or brand names, which the common-noun rule already removes.

| Leaf | Problem | Proposal |
|---|---|---|
| MAT.ROC | "rock" plainly includes pieces of rock (boulder, pebble, cobble); the leaf means rock types | noun **"type of rock"** |
| BLT.BLD | **my v0.3 bug:** the dwellings exclusion was dropped, but the definition still says "non-residential" | definition "A kind of building or structure, dwellings included (silo, pagoda, granary, lighthouse)." |
| ART.LIT | **my v0.3 bug:** the poetic-forms exclusion was dropped, but the definition still says "prose form" | definition "A genre or form of literature (novella, fable, satire, memoir)." |
| TOL.MPT + TOL.FST | bolt, nut and screw are plainly both mechanical parts and fasteners. In the dry run, all 14 broad mechanical-part questions were rejected. | new `overlap_group` **mechanical** |
| ERT.WAT + ERT.CST | bay, sound and estuary are plainly both | ERT.WAT joins `overlap_group` **landforms** (with LND, CST, GLC) |
| OCC.CRE + OCC.TRD | potter, weaver and jeweler are plainly both; 13 of 16 craft-trade broad questions were rejected | new `overlap_group` **crafts_arts**; drop CRE's "Craft trades (OCC.TRD)" exclusion |
| HOU.FAB | "cotton" and "wool" are plainly fabrics; the `textiles` overlap group already exists | drop the "Raw fibers" exclusion (rule 2) |

**Left alone:**
- **Marginal:** SCI.ANA (is a cell a body part?), HOU.GAR (hat, belt), HOU.FTW (socks), ART.MUS (blues, jazz), TOL.MED (ultrasound), TOL.FST (tape). The judges decide these by plain reading, and their leaves are already in overlap groups or the edge is rare.
- **FOD.DSH "savory dish":** still vague. Both models expect players to answer steak or egg. Decide this after the judge check on fresh questions (step 3b) shows whether v4 accepts such answers.
