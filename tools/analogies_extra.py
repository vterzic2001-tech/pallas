#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Rucno odabrane dodatne verbalne analogije (L1-L10) za question_bank.

Format: (level, A, B, C, answer, [3 distraktora], rule)
Stem se generira kao "A : B :: C : ?", rule je objasnjenje koraka.
"""
import json

ANALOGIES_EXTRA = [
    # ---------------- L1: mladunci, zvukovi, osnovni dijelovi, svakodnevica ----------------
    (1, "cow", "calf", "sheep", "lamb", ["goat", "foal", "kitten"], "A calf is a young cow; a lamb is a young sheep."),
    (1, "hen", "chick", "duck", "duckling", ["gosling", "cygnet", "piglet"], "A chick is a young hen; a duckling is a young duck."),
    (1, "dog", "bark", "cat", "meow", ["moo", "roar", "neigh"], "A dog barks; a cat meows."),
    (1, "bee", "buzz", "snake", "hiss", ["roar", "chirp", "croak"], "A bee buzzes; a snake hisses."),
    (1, "bird", "nest", "bee", "hive", ["burrow", "web", "den"], "A bird lives in a nest; a bee lives in a hive."),
    (1, "eye", "see", "ear", "hear", ["smell", "taste", "touch"], "An eye is used to see; an ear is used to hear."),
    (1, "hand", "glove", "foot", "sock", ["hat", "scarf", "belt"], "A glove covers a hand; a sock covers a foot."),
    (1, "tree", "forest", "star", "galaxy", ["sky", "moon", "cloud"], "A forest is a group of trees; a galaxy is a group of stars."),
    (1, "minute", "hour", "hour", "day", ["week", "month", "year"], "Sixty minutes make an hour; twenty-four hours make a day."),
    (1, "milk", "cow", "wool", "sheep", ["cotton", "silk", "goat"], "Milk comes from a cow; wool comes from a sheep."),
    (1, "pen", "write", "brush", "paint", ["erase", "cut", "measure"], "A pen is used to write; a brush is used to paint."),
    (1, "doctor", "hospital", "teacher", "school", ["library", "court", "bakery"], "A doctor works in a hospital; a teacher works in a school."),
    (1, "chef", "kitchen", "pilot", "cockpit", ["garage", "studio", "office"], "A chef works in a kitchen; a pilot works in a cockpit."),
    (1, "spring", "summer", "autumn", "winter", ["morning", "night", "noon"], "Spring is followed by summer; autumn is followed by winter."),

    # ---------------- L2: musko/zensko, zanrovi, suprotnosti, stanista ----------------
    (2, "bull", "cow", "stallion", "mare", ["lamb", "calf", "foal"], "A bull is a male cow; a stallion is a male horse, whose female is a mare."),
    (2, "doctor", "patient", "lawyer", "client", ["student", "judge", "witness"], "A doctor serves a patient; a lawyer serves a client."),
    (2, "hand", "wrist", "foot", "ankle", ["knee", "heel", "shin"], "A wrist connects the hand to the arm; an ankle connects the foot to the leg."),
    (2, "hat", "head", "shoe", "foot", ["hand", "leg", "arm"], "A hat is worn on the head; a shoe is worn on the foot."),
    (2, "thermometer", "temperature", "scale", "weight", ["time", "length", "speed"], "A thermometer measures temperature; a scale measures weight."),
    (2, "pirate", "ship", "astronaut", "spacecraft", ["submarine", "tank", "helicopter"], "A pirate sails a ship; an astronaut flies a spacecraft."),
    (2, "morning", "evening", "sunrise", "sunset", ["dawn", "noon", "moonlight"], "Morning is the opposite of evening; sunrise is the opposite of sunset."),
    (2, "open", "close", "push", "pull", ["lift", "hold", "drop"], "Open and close are opposites; push and pull are opposites."),
    (2, "up", "down", "left", "right", ["top", "side", "middle"], "Up and down are opposites; left and right are opposites."),
    (2, "big", "small", "tall", "short", ["heavy", "wide", "fast"], "Big and small are opposites; tall and short are opposites."),
    (2, "hot", "cold", "wet", "dry", ["warm", "damp", "cool"], "Hot and cold are opposites; wet and dry are opposites."),
    (2, "teacher", "school", "nurse", "hospital", ["farm", "factory", "museum"], "A teacher works in a school; a nurse works in a hospital."),
    (2, "baker", "bread", "brewer", "beer", ["wine", "cheese", "butter"], "A baker makes bread; a brewer makes beer."),
    (2, "beaver", "dam", "mole", "burrow", ["nest", "hive", "den"], "A beaver builds a dam; a mole digs a burrow."),
    (2, "cub", "bear", "joey", "kangaroo", ["lion", "tiger", "monkey"], "A cub is a young bear; a joey is a young kangaroo."),
    (2, "winter", "cold", "summer", "hot", ["wet", "dark", "windy"], "Winter is cold; summer is hot."),

    # ---------------- L3: alat -> radnja, kretanje, materijali, dijelovi ----------------
    (3, "ladder", "climb", "bridge", "cross", ["swim", "dig", "fly"], "A ladder is used to climb; a bridge is used to cross."),
    (3, "towel", "dry", "soap", "wash", ["cut", "cook", "paint"], "A towel is used to dry; soap is used to wash."),
    (3, "compass", "direction", "clock", "time", ["weight", "length", "temperature"], "A compass shows direction; a clock shows time."),
    (3, "knife", "bread", "scissors", "paper", ["water", "sugar", "milk"], "A knife is used to cut bread; scissors are used to cut paper."),
    (3, "horse", "gallop", "snake", "slither", ["hop", "swim", "fly"], "A horse gallops; a snake slithers."),
    (3, "eagle", "soar", "fish", "swim", ["walk", "hop", "crawl"], "An eagle soars in the air; a fish swims in the water."),
    (3, "cup", "handle", "door", "knob", ["roof", "window", "wall"], "A cup has a handle; a door has a knob."),
    (3, "cotton", "shirt", "leather", "belt", ["bread", "paper", "glass"], "A shirt can be made of cotton; a belt can be made of leather."),
    (3, "wool", "sweater", "flour", "bread", ["milk", "egg", "sugar"], "A sweater is made of wool; bread is made of flour."),
    (3, "bricks", "wall", "words", "sentence", ["letters", "paper", "ink"], "Bricks build a wall; words build a sentence."),
    (3, "page", "chapter", "chapter", "book", ["library", "word", "shelf"], "Pages make up a chapter; chapters make up a book."),
    (3, "second", "minute", "minute", "hour", ["day", "week", "month"], "A minute is made of seconds; an hour is made of minutes."),
    (3, "puppy", "dog", "sapling", "tree", ["flower", "bird", "leaf"], "A puppy grows into a dog; a sapling grows into a tree."),
    (3, "tadpole", "frog", "caterpillar", "butterfly", ["worm", "spider", "bee"], "A tadpole becomes a frog; a caterpillar becomes a butterfly."),
    (3, "milk", "butter", "grapes", "wine", ["bread", "cheese", "juice"], "Butter is made from milk; wine is made from grapes."),
    (3, "sum", "addition", "product", "multiplication", ["division", "subtraction", "fraction"], "The sum is the result of addition; the product is the result of multiplication."),

    # ---------------- L4: mjerni instrumenti, skupine, trajanje, opce znanje ----------------
    (4, "speedometer", "speed", "altimeter", "altitude", ["temperature", "depth", "pressure"], "A speedometer measures speed; an altimeter measures altitude."),
    (4, "bee", "swarm", "fish", "school", ["herd", "flock", "pack"], "A group of bees is a swarm; a group of fish is a school."),
    (4, "wolf", "pack", "cow", "herd", ["flock", "school", "pride"], "A group of wolves is a pack; a group of cows is a herd."),
    (4, "bird", "flock", "lion", "pride", ["herd", "pack", "swarm"], "A group of birds is a flock; a group of lions is a pride."),
    (4, "team", "coach", "orchestra", "conductor", ["musician", "audience", "composer"], "A coach leads a team; a conductor leads an orchestra."),
    (4, "map", "traveller", "recipe", "cook", ["farmer", "driver", "painter"], "A map guides a traveller; a recipe guides a cook."),
    (4, "thirst", "drink", "hunger", "eat", ["sleep", "run", "cook"], "Thirst makes you drink; hunger makes you eat."),
    (4, "day", "week", "month", "year", ["hour", "decade", "minute"], "Seven days make a week; twelve months make a year."),
    (4, "century", "hundred years", "decade", "ten years", ["fifty years", "a thousand years", "five years"], "A century is a hundred years; a decade is ten years."),
    (4, "north", "south", "east", "west", ["up", "middle", "side"], "North and south are opposite directions; east and west are opposite directions."),
    (4, "gram", "kilogram", "metre", "kilometre", ["litre", "second", "pound"], "A kilogram is a thousand grams; a kilometre is a thousand metres."),
    (4, "triangle", "three sides", "square", "four sides", ["five sides", "two sides", "six sides"], "A triangle has three sides; a square has four sides."),
    (4, "earth", "planet", "sun", "star", ["moon", "comet", "galaxy"], "The Earth is a planet; the Sun is a star."),
    (4, "symphony", "composer", "novel", "author", ["reader", "publisher", "character"], "A symphony is written by a composer; a novel is written by an author."),
    (4, "camel", "desert", "polar bear", "Arctic", ["jungle", "savanna", "ocean"], "A camel lives in the desert; a polar bear lives in the Arctic."),
    (4, "whisper", "shout", "walk", "run", ["crawl", "stand", "sit"], "Whisper is to shout as walk is to run: the second is the more forceful version of the first."),

    # ---------------- L5: nijanse znacenja, opreke, odnosi medu pojmovima ----------------
    (5, "cool", "cold", "warm", "hot", ["mild", "icy", "chilly"], "Cool is less extreme than cold; warm is less extreme than hot."),
    (5, "borrow", "lend", "buy", "sell", ["keep", "spend", "price"], "To borrow is the opposite of to lend; to buy is the opposite of to sell."),
    (5, "teacher", "student", "employer", "employee", ["manager", "colleague", "partner"], "A teacher teaches a student; an employer hires an employee."),
    (5, "paint", "portrait", "compose", "symphony", ["canvas", "brush", "gallery"], "You paint a portrait; you compose a symphony."),
    (5, "sculpt", "clay", "weave", "cloth", ["stone", "paint", "metal"], "You sculpt clay; you weave cloth."),
    (5, "teacher", "instructs", "mechanic", "repairs", ["builds", "sells", "paints"], "A teacher instructs; a mechanic repairs."),
    (5, "pilot", "flies", "sailor", "sails", ["swims", "drives", "dives"], "A pilot flies an aircraft; a sailor sails a ship."),
    (5, "author", "book", "sculptor", "statue", ["canvas", "poem", "building"], "An author creates a book; a sculptor creates a statue."),
    (5, "lawyer", "court", "surgeon", "operating room", ["classroom", "courtroom", "workshop"], "A lawyer works in a court; a surgeon works in an operating room."),
    (5, "poem", "stanza", "play", "act", ["chapter", "verse", "page"], "A stanza is a part of a poem; an act is a part of a play."),
    (5, "one", "many", "single", "multiple", ["double", "few", "zero"], "One is the opposite of many; single is the opposite of multiple."),
    (5, "thin", "thick", "narrow", "wide", ["long", "short", "tall"], "Thin and thick are opposites; narrow and wide are opposites."),
    (5, "empty", "full", "open", "closed", ["clear", "wide", "free"], "Empty and full are opposites; open and closed are opposites."),
    (5, "start", "finish", "arrive", "depart", ["travel", "stay", "return"], "Start and finish are opposites; arrive and depart are opposites."),
    (5, "ancient", "modern", "temporary", "permanent", ["brief", "old", "final"], "Ancient and modern are opposites; temporary and permanent are opposites."),

    # ---------------- L6: napredniji sinonimi i antonimi ----------------
    (6, "abundant", "plentiful", "scarce", "rare", ["ample", "rich", "generous"], "Abundant and plentiful are synonyms; scarce and rare are synonyms."),
    (6, "obedient", "compliant", "rebellious", "defiant", ["submissive", "loyal", "dutiful"], "Obedient and compliant are synonyms; rebellious and defiant are synonyms."),
    (6, "fragile", "delicate", "sturdy", "robust", ["brittle", "frail", "flimsy"], "Fragile and delicate are synonyms; sturdy and robust are synonyms."),
    (6, "cautious", "wary", "reckless", "careless", ["careful", "watchful", "prudent"], "Cautious and wary are synonyms; reckless and careless are synonyms."),
    (6, "praise", "applaud", "criticize", "condemn", ["compliment", "admire", "greet"], "Praise and applaud are synonyms as verbs; criticize and condemn are synonyms."),
    (6, "expand", "shrink", "ascend", "descend", ["climb", "rise", "soar"], "Expand and shrink are opposites; ascend and descend are opposites."),
    (6, "reveal", "conceal", "accept", "reject", ["approve", "receive", "agree"], "Reveal and conceal are opposites; accept and reject are opposites."),
    (6, "ancient", "modern", "foe", "friend", ["rival", "stranger", "enemy"], "Ancient and modern are antonyms; foe and friend are antonyms."),
    (6, "generous", "miserly", "bold", "timid", ["brave", "daring", "fearless"], "Generous and miserly are opposites; bold and timid are opposites."),
    (6, "gather", "disperse", "assemble", "scatter", ["collect", "unite", "join"], "Gather and disperse are opposites; assemble and scatter are opposites."),
    (6, "beginning", "end", "entrance", "exit", ["door", "gate", "lobby"], "Beginning and end are opposites; entrance and exit are opposites."),
    (6, "victory", "defeat", "ally", "enemy", ["partner", "friend", "traitor"], "Victory and defeat are opposites; ally and enemy are opposites."),
    (6, "major", "minor", "maximum", "minimum", ["medium", "average", "summit"], "Major and minor are opposites; maximum and minimum are opposites."),
    (6, "arrival", "departure", "birth", "death", ["life", "youth", "infancy"], "Arrival and departure are opposites; birth and death are opposites."),
    (6, "surface", "depth", "peak", "valley", ["summit", "slope", "cliff"], "Surface is the opposite of depth; peak is the opposite of valley."),
    (6, "frequent", "rare", "permanent", "temporary", ["lasting", "eternal", "constant"], "Frequent and rare are opposites; permanent and temporary are opposites."),

    # ---------------- L7: odnosi medu pojmovima (uzrok, uloga, dijelovi) ----------------
    (7, "thermometer", "fever", "barometer", "storm", ["heat", "altitude", "sunshine"], "A thermometer is used to detect fever; a barometer is used to predict a storm."),
    (7, "compass", "explorer", "rulebook", "referee", ["player", "spectator", "coach"], "A compass guides an explorer; a rulebook guides a referee."),
    (7, "lens", "glasses", "blade", "knife", ["handle", "sheath", "spoon"], "A lens is part of glasses; a blade is part of a knife."),
    (7, "spark", "fire", "seed", "plant", ["fruit", "branch", "leaf"], "A spark starts a fire; a seed starts a plant."),
    (7, "war", "peace", "poverty", "wealth", ["hunger", "misery", "conflict"], "War is the opposite of peace; poverty is the opposite of wealth."),
    (7, "inventor", "invention", "explorer", "discovery", ["laboratory", "passport", "map"], "An inventor creates an invention; an explorer makes a discovery."),
    (7, "frame", "picture", "border", "country", ["map", "wall", "river"], "A frame surrounds a picture; a border surrounds a country."),
    (7, "chapter", "book", "scene", "play", ["stage", "actor", "theatre"], "A chapter is a part of a book; a scene is a part of a play."),
    (7, "piston", "engine", "neuron", "brain", ["lung", "muscle", "bone"], "A piston is a moving part of an engine; a neuron is a cell of the brain."),
    (7, "audience", "theatre", "congregation", "church", ["market", "stadium", "school"], "An audience gathers in a theatre; a congregation gathers in a church."),
    (7, "judge", "sentence", "jury", "verdict", ["witness", "trial", "appeal"], "A judge delivers a sentence; a jury delivers a verdict."),
    (7, "fertilizer", "crops", "vaccine", "immunity", ["disease", "hospital", "syringe"], "Fertilizer helps crops grow; a vaccine helps immunity develop."),
    (7, "dictionary", "definition", "thesaurus", "synonym", ["spelling", "grammar", "translation"], "A dictionary explains definitions; a thesaurus lists synonyms."),
    (7, "anchor", "ship", "roots", "tree", ["soil", "leaf", "branch"], "An anchor holds a ship in place; roots hold a tree in place."),
    (7, "curtain", "stage", "blinds", "window", ["door", "roof", "floor"], "A curtain covers a stage; blinds cover a window."),

    # ---------------- L8: napredni vokabular (sinonimi) ----------------
    (8, "intrepid", "fearless", "craven", "cowardly", ["bold", "daring", "heroic"], "Intrepid and fearless are synonyms; craven and cowardly are synonyms."),
    (8, "austere", "plain", "ornate", "elaborate", ["simple", "bare", "stark"], "Austere and plain are synonyms; ornate and elaborate are synonyms."),
    (8, "prosaic", "dull", "exhilarating", "thrilling", ["tedious", "boring", "bland"], "Prosaic and dull are synonyms; exhilarating and thrilling are synonyms."),
    (8, "complacent", "self-satisfied", "anxious", "apprehensive", ["relaxed", "careless", "indifferent"], "Complacent and self-satisfied are synonyms; anxious and apprehensive are synonyms."),
    (8, "disparate", "different", "cognate", "related", ["unrelated", "distinct", "foreign"], "Disparate means different; cognate means related."),
    (8, "copious", "abundant", "meager", "scanty", ["plentiful", "ample", "profuse"], "Copious and abundant are synonyms; meager and scanty are synonyms."),
    (8, "impartial", "unbiased", "prejudiced", "biased", ["neutral", "fair", "objective"], "Impartial and unbiased are synonyms; prejudiced and biased are synonyms."),
    (8, "plausible", "believable", "absurd", "ridiculous", ["reasonable", "credible", "logical"], "Plausible and believable are synonyms; absurd and ridiculous are synonyms."),
    (8, "commend", "praise", "rebuke", "scold", ["applaud", "compliment", "thank"], "Commend and praise are synonyms; rebuke and scold are synonyms."),
    (8, "mitigate", "lessen", "aggravate", "worsen", ["reduce", "ease", "soothe"], "Mitigate and lessen are synonyms; aggravate and worsen are synonyms."),
    (8, "surplus", "excess", "deficit", "shortfall", ["profit", "balance", "gain"], "Surplus and excess are synonyms; deficit and shortfall are synonyms."),
    (8, "adept", "skilled", "inept", "incompetent", ["expert", "capable", "talented"], "Adept and skilled are synonyms; inept and incompetent are synonyms."),
    (8, "concise", "succinct", "rambling", "long-winded", ["brief", "terse", "compact"], "Concise and succinct are synonyms; rambling and long-winded are synonyms."),
    (8, "indifferent", "unconcerned", "zealous", "enthusiastic", ["apathetic", "aloof", "detached"], "Indifferent and unconcerned are synonyms; zealous and enthusiastic are synonyms."),
    (8, "obsolete", "outdated", "novel", "new", ["ancient", "dated", "old"], "Obsolete and outdated are synonyms; novel and new are synonyms."),
    (8, "eradicate", "eliminate", "foster", "encourage", ["destroy", "remove", "abolish"], "Eradicate and eliminate are synonyms; foster and encourage are synonyms."),
    (8, "stagnant", "motionless", "vibrant", "lively", ["static", "idle", "still"], "Stagnant and motionless are synonyms; vibrant and lively are synonyms."),

    # ---------------- L9: struka, znanost, kultura, pojmovi ----------------
    (9, "playwright", "play", "screenwriter", "screenplay", ["novel", "poem", "review"], "A playwright writes a play; a screenwriter writes a screenplay."),
    (9, "choreographer", "dance", "composer", "music", ["painting", "poem", "film"], "A choreographer creates dance; a composer creates music."),
    (9, "numismatist", "coins", "philatelist", "stamps", ["books", "maps", "shells"], "A numismatist collects coins; a philatelist collects stamps."),
    (9, "ornithologist", "birds", "entomologist", "insects", ["plants", "rocks", "fish"], "An ornithologist studies birds; an entomologist studies insects."),
    (9, "botanist", "plants", "geologist", "rocks", ["stars", "animals", "oceans"], "A botanist studies plants; a geologist studies rocks."),
    (9, "acoustics", "sound", "optics", "light", ["heat", "motion", "magnetism"], "Acoustics is the study of sound; optics is the study of light."),
    (9, "vinyl", "records", "canvas", "paintings", ["galleries", "brushes", "frames"], "Vinyl is the material of records; canvas is the material of paintings."),
    (9, "pandemic", "disease", "famine", "starvation", ["harvest", "plenty", "feast"], "A pandemic is a widespread disease; a famine is widespread starvation."),
    (9, "monarchy", "king", "oligarchy", "few", ["people", "priests", "army"], "A monarchy is ruled by a king; an oligarchy is ruled by a few."),
    (9, "protagonist", "hero", "antagonist", "villain", ["narrator", "author", "witness"], "A protagonist is the hero of a story; an antagonist is the villain."),
    (9, "prologue", "novel", "overture", "opera", ["poem", "painting", "speech"], "A prologue opens a novel; an overture opens an opera."),
    (9, "autobiography", "author", "biography", "subject", ["publisher", "narrator", "reader"], "An autobiography is written about its own author; a biography is written about its subject."),
    (9, "rhyme", "poetry", "harmony", "music", ["painting", "architecture", "speech"], "Rhyme is a feature of poetry; harmony is a feature of music."),
    (9, "vaccine", "immunity", "armor", "protection", ["attack", "weapon", "wound"], "A vaccine gives immunity; armor gives protection."),
    (9, "glacier", "ice", "dune", "sand", ["water", "rock", "snow"], "A glacier is a mass of ice; a dune is a mass of sand."),
    (9, "famine", "food", "drought", "water", ["soil", "crops", "heat"], "A famine is a shortage of food; a drought is a shortage of water."),
    (9, "constellation", "astronomy", "fossil", "paleontology", ["geology", "biology", "archaeology"], "Constellations are studied in astronomy; fossils are studied in paleontology."),

    # ---------------- L10: napredni vokabular (sinonimi/antonimi) ----------------
    (10, "indefatigable", "tireless", "indolent", "lazy", ["energetic", "diligent", "industrious"], "Indefatigable and tireless are synonyms; indolent and lazy are synonyms."),
    (10, "recalcitrant", "unruly", "docile", "compliant", ["stubborn", "defiant", "rebellious"], "Recalcitrant and unruly are synonyms; docile and compliant are synonyms."),
    (10, "ineffable", "indescribable", "tangible", "palpable", ["intangible", "vague", "abstract"], "Ineffable and indescribable are synonyms; tangible and palpable are synonyms."),
    (10, "venerate", "revere", "despise", "loathe", ["admire", "respect", "honor"], "Venerate and revere are synonyms; despise and loathe are synonyms."),
    (10, "ameliorate", "improve", "exacerbate", "aggravate", ["relieve", "ease", "soothe"], "Ameliorate and improve are synonyms; exacerbate and aggravate are synonyms."),
    (10, "supercilious", "arrogant", "humble", "modest", ["haughty", "proud", "vain"], "Supercilious and arrogant are synonyms; humble and modest are synonyms."),
    (10, "querulous", "complaining", "contented", "satisfied", ["peevish", "petulant", "dissatisfied"], "Querulous and complaining are synonyms; contented and satisfied are synonyms."),
    (10, "innocuous", "harmless", "noxious", "harmful", ["safe", "benign", "mild"], "Innocuous and harmless are synonyms; noxious and harmful are synonyms."),
    (10, "alacrity", "eagerness", "reluctance", "hesitation", ["enthusiasm", "zeal", "readiness"], "Alacrity and eagerness are synonyms; reluctance and hesitation are synonyms."),
    (10, "penchant", "fondness", "aversion", "dislike", ["liking", "preference", "taste"], "Penchant and fondness are synonyms; aversion and dislike are synonyms."),
    (10, "tractable", "manageable", "unruly", "uncontrollable", ["obedient", "docile", "compliant"], "Tractable and manageable are synonyms; unruly and uncontrollable are synonyms."),
    (10, "acuity", "sharpness", "lethargy", "sluggishness", ["alertness", "vigor", "energy"], "Acuity and sharpness are synonyms; lethargy and sluggishness are synonyms."),
    (10, "zenith", "peak", "nadir", "lowest point", ["summit", "climax", "high point"], "Zenith and peak are synonyms; nadir and lowest point are synonyms."),
    (10, "salient", "prominent", "negligible", "insignificant", ["notable", "striking", "major"], "Salient and prominent are synonyms; negligible and insignificant are synonyms."),
    (10, "perfunctory", "cursory", "meticulous", "painstaking", ["careless", "hasty", "sloppy"], "Perfunctory and cursory are synonyms; meticulous and painstaking are synonyms."),
    (10, "cogent", "convincing", "specious", "misleading", ["sound", "valid", "logical"], "Cogent and convincing are synonyms; specious and misleading are synonyms."),
    (10, "prodigious", "enormous", "minuscule", "tiny", ["huge", "vast", "immense"], "Prodigious and enormous are synonyms; minuscule and tiny are synonyms."),
]


def gen_analogies_extra(rng):
    items = []
    for level, a, b, c, answer, distractors, rule in ANALOGIES_EXTRA:
        opts = [answer] + list(distractors)
        assert len(set(opts)) == 4, (a, b, c, opts)
        assert answer not in distractors and len(distractors) == 3, (a, b, c, opts)
        rng.shuffle(opts)
        items.append({
            "category_slug": "analogies", "difficulty": level,
            "stem": f"{a} : {b} :: {c} : ?",
            "options_json": json.dumps(opts), "correct_index": opts.index(answer),
            "rule": rule, "derivation": "", "why_wrong_json": "{}", "grid_json": "[]",
        })
    return items
