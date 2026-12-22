"""Built-in list of everyday foods with typical values per 100 g, so a search for "egg" finds
something even before the user has saved any foods.

Values are typical figures from standard food composition tables (USDA / NEVO style), rounded.
They are estimates: brands and recipes vary. Each entry has a normal portion so logging is one tap.
Aliases include Dutch names, so "ei", "kipfilet" or "havermout" work too.
"""

from __future__ import annotations

import re
import unicodedata

# key: (name, kcal, protein, carbs, fat, fiber, portion_g, portion_label, aliases)
_FOODS: dict[str, tuple] = {
    # Eggs and dairy
    "egg": ("Egg, whole (boiled or raw)", 143, 12.6, 0.7, 9.5, 0, 50, "1 egg", "eggs boiled egg ei eieren gekookt ei"),
    "egg-fried": ("Egg, fried", 196, 13.6, 0.8, 14.8, 0, 46, "1 egg", "fried egg spiegelei gebakken ei"),
    "egg-scrambled": ("Scrambled eggs", 149, 10, 1.6, 11, 0, 120, "2 eggs", "roerei"),
    "egg-white": ("Egg white", 52, 10.9, 0.7, 0.2, 0, 33, "1 egg white", "eiwit"),
    "milk-whole": ("Milk, whole", 61, 3.2, 4.8, 3.3, 0, 250, "1 glass", "volle melk"),
    "milk-semi": ("Milk, semi-skimmed", 46, 3.4, 4.8, 1.5, 0, 250, "1 glass", "halfvolle melk melk"),
    "milk-skim": ("Milk, skimmed", 35, 3.4, 4.9, 0.1, 0, 250, "1 glass", "magere melk"),
    "oat-drink": ("Oat drink", 46, 1, 6.6, 1.5, 0.8, 250, "1 glass", "oat milk haverdrank havermelk"),
    "soy-drink": ("Soy drink", 39, 3, 2.5, 1.8, 0.5, 250, "1 glass", "soy milk sojadrink sojamelk"),
    "yogurt": ("Yogurt, plain (semi-skimmed)", 50, 4, 5, 1.5, 0, 150, "1 bowl", "yoghurt halfvolle yoghurt"),
    "yogurt-greek": ("Greek yogurt (10% fat)", 122, 3.8, 3.5, 10, 0, 150, "1 bowl", "griekse yoghurt"),
    "yogurt-greek-0": ("Greek yogurt, fat-free", 59, 10.3, 3.6, 0.4, 0, 150, "1 bowl", "griekse yoghurt 0%"),
    "skyr": ("Skyr, plain", 63, 11, 4, 0.2, 0, 150, "1 bowl", ""),
    "quark": ("Quark, low-fat", 57, 9.5, 3.8, 0.2, 0, 150, "1 bowl", "kwark magere kwark"),
    "cottage-cheese": ("Cottage cheese", 98, 11.1, 3.4, 4.3, 0, 100, "1/2 tub", "huttenkase huttenkaese"),
    "gouda": ("Gouda cheese", 356, 24.9, 2.2, 27.4, 0, 20, "1 slice", "cheese kaas jonge kaas belegen kaas"),
    "cheddar": ("Cheddar cheese", 403, 24.9, 1.3, 33.1, 0, 30, "1 slice", "cheese kaas"),
    "mozzarella": ("Mozzarella", 280, 18, 2.2, 22, 0, 125, "1 ball", "cheese kaas"),
    "feta": ("Feta", 264, 14.2, 4.1, 21.3, 0, 30, "1 piece", "cheese kaas"),
    "parmesan": ("Parmesan", 392, 35.8, 3.2, 25.8, 0, 10, "1 tbsp grated", "cheese kaas parmezaan"),
    "cream-cheese": ("Cream cheese", 342, 5.9, 4.1, 34.2, 0, 20, "1 tbsp", "roomkaas philadelphia"),
    "butter": ("Butter", 717, 0.9, 0.1, 81.1, 0, 10, "1 pat", "boter roomboter"),
    "cream": ("Whipping cream", 340, 2.8, 2.7, 36, 0, 15, "1 tbsp", "slagroom room"),

    # Bread, grains and potatoes
    "oats": ("Oats (dry)", 379, 13.2, 67.7, 6.5, 10.1, 40, "1 portion", "oatmeal rolled oats havermout"),
    "porridge": ("Porridge made with water", 71, 2.5, 12, 1.5, 1.7, 250, "1 bowl", "oatmeal pap havermoutpap"),
    "muesli": ("Muesli", 370, 10, 66, 6, 8, 45, "1 bowl", ""),
    "granola": ("Granola", 450, 10, 60, 18, 7, 45, "1 bowl", "crunchy muesli cruesli"),
    "cornflakes": ("Cornflakes", 378, 7, 84, 0.9, 3, 30, "1 bowl", "cereal"),
    "bread-white": ("Bread, white", 266, 7.6, 49, 3.3, 2.7, 35, "1 slice", "wit brood boterham toast"),
    "bread-wholemeal": ("Bread, wholemeal", 247, 13, 41, 3.4, 7, 35, "1 slice", "volkorenbrood bruin brood boterham"),
    "sourdough": ("Sourdough bread", 272, 10.8, 51.9, 2.4, 2.2, 50, "1 slice", "zuurdesem desem"),
    "baguette": ("Baguette", 272, 10.8, 51.9, 2.4, 2.2, 60, "1 piece", "stokbrood french bread"),
    "wrap": ("Tortilla wrap", 306, 8.2, 50, 8, 3.5, 60, "1 wrap", "tortilla"),
    "bagel": ("Bagel", 257, 10, 50.5, 1.6, 2.2, 100, "1 bagel", ""),
    "croissant": ("Croissant", 406, 8.2, 45.8, 21, 2.6, 60, "1 croissant", ""),
    "crispbread": ("Crispbread (rye)", 366, 7.9, 82.2, 1.3, 16.5, 10, "1 slice", "knackebrod cracker"),
    "rice-white": ("Rice, white (cooked)", 130, 2.7, 28.2, 0.3, 0.4, 180, "1 portion", "rijst witte rijst"),
    "rice-white-dry": ("Rice, white (dry)", 360, 6.6, 79, 0.6, 1.3, 75, "1 portion", "rijst ongekookt"),
    "rice-brown": ("Rice, brown (cooked)", 123, 2.7, 25.6, 1, 1.6, 180, "1 portion", "zilvervliesrijst bruine rijst"),
    "rice-cake": ("Rice cake", 387, 8.2, 81.5, 2.8, 4.2, 9, "1 cake", "rijstwafel"),
    "pasta": ("Pasta (cooked)", 158, 5.8, 30.9, 0.9, 1.8, 200, "1 portion", "spaghetti penne macaroni fusilli"),
    "pasta-dry": ("Pasta (dry)", 371, 13, 74.7, 1.5, 3.2, 85, "1 portion", "spaghetti penne macaroni ongekookt"),
    "pasta-wholewheat": ("Wholewheat pasta (cooked)", 149, 6, 30, 1.7, 3.9, 200, "1 portion", "volkoren pasta"),
    "noodles": ("Egg noodles (cooked)", 138, 4.5, 25, 2.1, 1.2, 200, "1 portion", "noedels mie bami"),
    "couscous": ("Couscous (cooked)", 112, 3.8, 23.2, 0.2, 1.4, 150, "1 portion", ""),
    "quinoa": ("Quinoa (cooked)", 120, 4.4, 21.3, 1.9, 2.8, 150, "1 portion", ""),
    "potato": ("Potatoes, boiled", 87, 1.9, 20.1, 0.1, 1.8, 200, "1 portion", "aardappel aardappelen"),
    "potato-baked": ("Baked potato", 93, 2.5, 21.2, 0.1, 2.2, 200, "1 potato", "aardappel jacket potato"),
    "mashed-potato": ("Mashed potatoes", 113, 1.9, 16.8, 4.2, 1.5, 200, "1 portion", "aardappelpuree puree stamppot"),
    "fries": ("French fries", 312, 3.4, 41, 15, 3.8, 150, "1 portion", "patat friet frites"),
    "sweet-potato": ("Sweet potato (baked)", 90, 2, 20.7, 0.2, 3.3, 200, "1 portion", "zoete aardappel bataat"),

    # Meat, fish and vegetarian protein
    "chicken-breast": ("Chicken breast (cooked)", 165, 31, 0, 3.6, 0, 150, "1 fillet", "chicken kip kipfilet"),
    "chicken-breast-raw": ("Chicken breast (raw)", 120, 22.5, 0, 2.6, 0, 150, "1 fillet", "chicken kip kipfilet rauw"),
    "chicken-thigh": ("Chicken thigh (cooked)", 209, 26, 0, 10.9, 0, 100, "1 thigh", "chicken kip kippendij kipdij"),
    "turkey": ("Turkey breast (cooked)", 135, 30, 0, 1, 0, 125, "1 portion", "kalkoen kalkoenfilet"),
    "beef-mince": ("Minced beef (cooked)", 250, 26, 0, 15, 0, 125, "1 portion", "ground beef gehakt rundergehakt"),
    "mince-mixed": ("Minced beef and pork (raw)", 234, 18.4, 0, 17.8, 0, 125, "1 portion", "gehakt half om half"),
    "burger": ("Beef burger (cooked)", 254, 25.9, 0, 16, 0, 100, "1 patty", "hamburger"),
    "steak": ("Beef steak (cooked)", 200, 29, 0, 9, 0, 180, "1 steak", "biefstuk"),
    "pork-tenderloin": ("Pork tenderloin (cooked)", 143, 26.2, 0, 3.5, 0, 125, "1 portion", "varkenshaas"),
    "pork-chop": ("Pork chop (cooked)", 231, 25.7, 0, 13.6, 0, 150, "1 chop", "karbonade"),
    "bacon": ("Bacon (cooked)", 541, 37, 1.4, 42, 0, 10, "1 slice", "spek ontbijtspek"),
    "ham": ("Ham, sliced", 110, 18, 1.5, 3.5, 0, 20, "1 slice", "beenham achterham"),
    "salami": ("Salami", 400, 22, 1.5, 34, 0, 10, "1 slice", ""),
    "sausage": ("Pork sausage (cooked)", 300, 14, 2, 26, 0, 75, "1 sausage", "worst braadworst"),
    "smoked-sausage": ("Smoked sausage", 300, 12, 2, 27, 0, 70, "1 piece", "rookworst"),
    "salmon": ("Salmon (cooked)", 206, 22.1, 0, 12.4, 0, 125, "1 fillet", "zalm"),
    "smoked-salmon": ("Smoked salmon", 117, 18.3, 0, 4.3, 0, 50, "2 slices", "gerookte zalm"),
    "tuna": ("Tuna, canned in water", 116, 25.5, 0, 0.8, 0, 120, "1 can (drained)", "tonijn"),
    "tuna-oil": ("Tuna, canned in oil", 190, 26, 0, 9.5, 0, 120, "1 can (drained)", "tonijn in olie"),
    "cod": ("Cod (cooked)", 105, 22.8, 0, 0.9, 0, 125, "1 fillet", "kabeljauw witvis"),
    "shrimp": ("Shrimp (cooked)", 99, 24, 0.2, 0.3, 0, 100, "1 portion", "prawns garnalen"),
    "mackerel": ("Mackerel, smoked", 290, 19, 0, 24, 0, 75, "1 fillet", "makreel"),
    "herring": ("Herring (maatjes)", 210, 14, 0, 17, 0, 80, "1 herring", "haring maatjes"),
    "tofu": ("Tofu", 144, 17.3, 2.8, 8.7, 2.3, 100, "1 portion", ""),
    "tempeh": ("Tempeh", 192, 20.3, 7.6, 10.8, 0, 100, "1 portion", ""),
    "falafel": ("Falafel", 333, 13.3, 31.8, 17.8, 4.9, 60, "3 balls", ""),
    "veggie-burger": ("Veggie burger", 177, 15.7, 14.3, 6.3, 4.9, 90, "1 burger", "vegaburger vegetarische burger"),

    # Beans, lentils and spreads
    "lentils": ("Lentils (cooked)", 116, 9, 20.1, 0.4, 7.9, 150, "1 portion", "linzen"),
    "chickpeas": ("Chickpeas (cooked)", 164, 8.9, 27.4, 2.6, 7.6, 150, "1 portion", "kikkererwten"),
    "kidney-beans": ("Kidney beans (cooked)", 127, 8.7, 22.8, 0.5, 6.4, 150, "1 portion", "kidneybonen bruine bonen"),
    "black-beans": ("Black beans (cooked)", 132, 8.9, 23.7, 0.5, 8.7, 150, "1 portion", "zwarte bonen"),
    "baked-beans": ("Baked beans in tomato sauce", 78, 4.7, 12.9, 0.2, 3.7, 200, "1/2 can", "witte bonen in tomatensaus"),
    "peas": ("Green peas (cooked)", 84, 5.4, 15.6, 0.2, 5.5, 100, "1 portion", "doperwten erwten"),
    "edamame": ("Edamame", 121, 11.9, 8.9, 5.2, 5.2, 100, "1 portion", "sojabonen"),
    "hummus": ("Hummus", 166, 7.9, 14.3, 9.6, 6, 30, "2 tbsp", "houmous"),
    "peanut-butter": ("Peanut butter", 588, 25, 20, 50, 6, 15, "1 tbsp", "pindakaas"),

    # Vegetables
    "broccoli": ("Broccoli (cooked)", 35, 2.4, 7.2, 0.4, 3.3, 150, "1 portion", ""),
    "cauliflower": ("Cauliflower (cooked)", 23, 1.8, 4.1, 0.5, 2.3, 150, "1 portion", "bloemkool"),
    "green-beans": ("Green beans (cooked)", 35, 1.9, 7.9, 0.3, 3.2, 150, "1 portion", "sperziebonen haricots verts"),
    "spinach": ("Spinach", 23, 2.9, 3.6, 0.4, 2.2, 100, "1 portion", "spinazie"),
    "kale": ("Kale", 35, 2.9, 4.4, 1.5, 4.1, 100, "1 portion", "boerenkool"),
    "red-cabbage": ("Red cabbage", 31, 1.4, 7.4, 0.2, 2.1, 150, "1 portion", "rode kool"),
    "carrot": ("Carrot", 41, 0.9, 9.6, 0.2, 2.8, 70, "1 carrot", "wortel wortels peen"),
    "tomato": ("Tomato", 18, 0.9, 3.9, 0.2, 1.2, 120, "1 tomato", "tomaat tomaten"),
    "cucumber": ("Cucumber", 15, 0.7, 3.6, 0.1, 0.5, 100, "1/3 cucumber", "komkommer"),
    "lettuce": ("Lettuce", 15, 1.4, 2.9, 0.2, 1.3, 50, "1 handful", "salad sla"),
    "bell-pepper": ("Bell pepper", 31, 1, 6, 0.3, 2.1, 120, "1 pepper", "paprika"),
    "onion": ("Onion", 40, 1.1, 9.3, 0.1, 1.7, 100, "1 onion", "ui uien"),
    "mushrooms": ("Mushrooms", 22, 3.1, 3.3, 0.3, 1, 100, "1 portion", "champignons"),
    "courgette": ("Courgette", 17, 1.2, 3.1, 0.3, 1, 200, "1 courgette", "zucchini"),
    "asparagus": ("Asparagus (cooked)", 22, 2.4, 4.1, 0.2, 2, 150, "1 portion", "asperges"),
    "sweetcorn": ("Sweetcorn", 86, 3.3, 18.7, 1.4, 2, 80, "1 portion", "corn mais"),
    "avocado": ("Avocado", 160, 2, 8.5, 14.7, 6.7, 75, "1/2 avocado", ""),

    # Fruit
    "banana": ("Banana", 89, 1.1, 22.8, 0.3, 2.6, 120, "1 banana", "banaan"),
    "apple": ("Apple", 52, 0.3, 13.8, 0.2, 2.4, 180, "1 apple", "appel"),
    "pear": ("Pear", 57, 0.4, 15.2, 0.1, 3.1, 180, "1 pear", "peer"),
    "orange": ("Orange", 47, 0.9, 11.8, 0.1, 2.4, 140, "1 orange", "sinaasappel"),
    "mandarin": ("Mandarin", 53, 0.8, 13.3, 0.3, 1.8, 75, "1 mandarin", "mandarijn clementine"),
    "strawberries": ("Strawberries", 32, 0.7, 7.7, 0.3, 2, 150, "1 bowl", "aardbeien"),
    "blueberries": ("Blueberries", 57, 0.7, 14.5, 0.3, 2.4, 125, "1 punnet", "blauwe bessen blauwbessen"),
    "raspberries": ("Raspberries", 52, 1.2, 11.9, 0.7, 6.5, 125, "1 punnet", "frambozen"),
    "grapes": ("Grapes", 69, 0.7, 18.1, 0.2, 0.9, 100, "1 handful", "druiven"),
    "kiwi": ("Kiwi", 61, 1.1, 14.7, 0.5, 3, 75, "1 kiwi", ""),
    "mango": ("Mango", 60, 0.8, 15, 0.4, 1.6, 150, "1/2 mango", ""),
    "pineapple": ("Pineapple", 50, 0.5, 13.1, 0.1, 1.4, 150, "1 portion", "ananas"),
    "watermelon": ("Watermelon", 30, 0.6, 7.6, 0.2, 0.4, 250, "1 slice", "watermeloen"),
    "dates": ("Dates (medjool)", 277, 1.8, 75, 0.2, 6.7, 24, "1 date", "dadels"),
    "raisins": ("Raisins", 299, 3.1, 79.2, 0.5, 3.7, 30, "1 handful", "rozijnen"),

    # Nuts and seeds
    "almonds": ("Almonds", 579, 21.2, 21.6, 49.9, 12.5, 25, "1 handful", "amandelen nuts noten"),
    "walnuts": ("Walnuts", 654, 15.2, 13.7, 65.2, 6.7, 25, "1 handful", "walnoten nuts noten"),
    "peanuts": ("Peanuts", 567, 25.8, 16.1, 49.2, 8.5, 25, "1 handful", "pindas nuts noten"),
    "cashews": ("Cashews", 553, 18.2, 30.2, 43.9, 3.3, 25, "1 handful", "cashewnoten nuts noten"),
    "mixed-nuts": ("Mixed nuts", 607, 20, 21, 54, 7, 25, "1 handful", "notenmix gemengde noten"),
    "chia": ("Chia seeds", 486, 16.5, 42.1, 30.7, 34.4, 15, "1 tbsp", "chiazaad"),
    "sunflower-seeds": ("Sunflower seeds", 584, 20.8, 20, 51.5, 8.6, 15, "1 tbsp", "zonnebloempitten"),

    # Oils, sauces and sweet spreads
    "olive-oil": ("Olive oil", 884, 0, 0, 100, 0, 10, "1 tbsp", "oil olie olijfolie"),
    "sunflower-oil": ("Sunflower oil", 884, 0, 0, 100, 0, 10, "1 tbsp", "oil olie zonnebloemolie"),
    "mayonnaise": ("Mayonnaise", 680, 1, 0.6, 75, 0, 15, "1 tbsp", "mayo mayonaise"),
    "ketchup": ("Ketchup", 101, 1, 27, 0.1, 0, 15, "1 tbsp", "tomatenketchup"),
    "pesto": ("Pesto", 420, 5, 6, 42, 0, 30, "2 tbsp", ""),
    "pasta-sauce": ("Tomato pasta sauce", 50, 1.5, 8, 1.5, 1.5, 125, "1 portion", "pastasaus tomatensaus"),
    "soy-sauce": ("Soy sauce", 53, 8.1, 4.9, 0.6, 0.8, 15, "1 tbsp", "sojasaus ketjap"),
    "honey": ("Honey", 304, 0.3, 82.4, 0, 0, 15, "1 tbsp", "honing"),
    "jam": ("Jam", 278, 0.4, 69, 0.1, 1, 15, "1 tbsp", "jam confituur"),
    "choco-spread": ("Hazelnut chocolate spread", 539, 6.3, 57.5, 30.9, 3.4, 15, "1 tbsp", "nutella chocopasta"),
    "hagelslag": ("Chocolate sprinkles", 476, 5, 68, 20, 4, 15, "on 1 slice", "hagelslag"),
    "sugar": ("Sugar", 387, 0, 100, 0, 0, 5, "1 tsp", "suiker"),

    # Snacks, sweets and meals
    "dark-chocolate": ("Dark chocolate (70%)", 598, 7.8, 45.9, 42.6, 10.9, 20, "2 squares", "pure chocolade"),
    "milk-chocolate": ("Milk chocolate", 535, 7.7, 59.4, 29.7, 3.4, 20, "2 squares", "melkchocolade"),
    "crisps": ("Potato crisps", 536, 7, 53, 34.6, 4.4, 30, "1 small bag", "chips"),
    "popcorn": ("Popcorn", 500, 9, 57, 27, 10, 30, "1 small bowl", ""),
    "biscuit": ("Biscuit / cookie", 488, 5.5, 65, 23, 2, 15, "1 biscuit", "cookie koekje"),
    "stroopwafel": ("Stroopwafel", 455, 4, 65, 19, 1, 30, "1 stroopwafel", ""),
    "ontbijtkoek": ("Ontbijtkoek (spiced cake)", 324, 3.9, 73, 1.3, 2.5, 25, "1 slice", "peperkoek"),
    "cake": ("Cake", 410, 6, 50, 20, 1, 50, "1 slice", "taart cake"),
    "ice-cream": ("Ice cream (vanilla)", 207, 3.5, 23.6, 11, 0.7, 60, "1 scoop", "ijs roomijs"),
    "muesli-bar": ("Muesli bar", 430, 6, 64, 16, 4, 25, "1 bar", "mueslireep granola bar"),
    "protein-bar": ("Protein bar", 360, 30, 35, 12, 5, 55, "1 bar", "eiwitreep"),
    "protein-powder": ("Whey protein powder", 380, 75, 8, 6, 0, 30, "1 scoop", "whey eiwitshake protein shake"),
    "pizza": ("Pizza margherita", 266, 11.4, 33.3, 9.7, 2.3, 110, "1 slice", ""),
    "lasagna": ("Lasagne", 150, 8.5, 13, 7, 1, 300, "1 portion", "lasagna"),
    "bolognese": ("Spaghetti bolognese", 132, 7, 15, 4.5, 1.5, 350, "1 plate", "spaghetti"),
    "nasi": ("Nasi goreng", 170, 6, 22, 6.5, 1.5, 300, "1 portion", "fried rice nasi"),
    "sushi": ("Sushi", 150, 6, 28, 1.2, 0.8, 200, "8 pieces", ""),
    "kroket": ("Kroket", 240, 7, 18, 15, 1, 70, "1 kroket", "croquette"),
    "frikandel": ("Frikandel", 275, 12, 8, 21, 0.5, 70, "1 frikandel", ""),

    # Drinks
    "orange-juice": ("Orange juice", 45, 0.7, 10.4, 0.2, 0.2, 200, "1 glass", "sinaasappelsap jus d'orange"),
    "apple-juice": ("Apple juice", 46, 0.1, 11.3, 0.1, 0.2, 200, "1 glass", "appelsap"),
    "cola": ("Cola", 42, 0, 10.6, 0, 0, 330, "1 can", "coca cola coke frisdrank soda"),
    "cola-zero": ("Cola zero / light", 0.3, 0, 0, 0, 0, 330, "1 can", "diet coke cola light"),
    "beer": ("Beer", 43, 0.5, 3.6, 0, 0, 250, "1 glass", "bier pils"),
    "wine-red": ("Red wine", 85, 0.1, 2.6, 0, 0, 150, "1 glass", "wine wijn rode wijn"),
    "wine-white": ("White wine", 82, 0.1, 2.6, 0, 0, 150, "1 glass", "wine wijn witte wijn"),
    "coffee": ("Coffee, black", 1, 0.1, 0, 0, 0, 200, "1 cup", "koffie espresso"),
    "cappuccino": ("Cappuccino", 41, 2.2, 3.3, 2, 0, 180, "1 cup", "flat white koffie"),
    "latte": ("Latte", 50, 2.7, 4, 2.6, 0, 250, "1 glass", "koffie verkeerd latte macchiato"),
    "tea": ("Tea (no sugar)", 1, 0, 0.2, 0, 0, 250, "1 cup", "thee"),
}

FIELDS = ("name", "kcal", "protein", "carbs", "fat", "fiber", "serving_g", "serving_label")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _entry(key: str) -> dict:
    values = _FOODS[key]
    return {"key": key, **dict(zip(FIELDS, values[:8])), "source": "common"}


_INDEX = {key: (_norm(v[0]), _norm(f"{v[0]} {v[8]}").split()) for key, v in _FOODS.items()}


# Per-food metadata, explicit for every entry: key -> (group, category, allergen tags).
# group: food | condiment | drink | supplement. category (for variety in suggestions):
# protein | starch | dairy | produce | treat | other. Treats are never suggested by 'what fits'.
# Allergen tags use the keys in nutrition/allergens.py. Tags are conservative ("may contain"
# counts): a tag means unsafe for that allergy. An empty set means "checked, none".
_G, _C, _D, _S = "food", "condiment", "drink", "supplement"
_DAIRY = "dairy lactose"
_META: dict[str, tuple[str, str, str]] = {
    # Eggs and dairy
    "egg": (_G, "protein", "eggs"),
    "egg-fried": (_G, "protein", "eggs dairy lactose"),
    "egg-scrambled": (_G, "protein", f"eggs {_DAIRY}"),
    "egg-white": (_G, "protein", "eggs"),
    "milk-whole": (_G, "dairy", _DAIRY),
    "milk-semi": (_G, "dairy", _DAIRY),
    "milk-skim": (_G, "dairy", _DAIRY),
    "oat-drink": (_G, "dairy", "gluten"),
    "soy-drink": (_G, "dairy", "soy"),
    "yogurt": (_G, "dairy", _DAIRY),
    "yogurt-greek": (_G, "dairy", _DAIRY),
    "yogurt-greek-0": (_G, "dairy", _DAIRY),
    "skyr": (_G, "dairy", _DAIRY),
    "quark": (_G, "dairy", _DAIRY),
    "cottage-cheese": (_G, "dairy", _DAIRY),
    "gouda": (_G, "dairy", "dairy"),
    "cheddar": (_G, "dairy", "dairy"),
    "mozzarella": (_G, "dairy", _DAIRY),
    "feta": (_G, "dairy", "dairy"),
    "parmesan": (_G, "dairy", "dairy"),
    "cream-cheese": (_G, "dairy", _DAIRY),
    "butter": (_C, "other", _DAIRY),
    "cream": (_C, "other", _DAIRY),
    # Bread, grains and potatoes
    "oats": (_G, "starch", "gluten"),
    "porridge": (_G, "starch", "gluten"),
    "muesli": (_G, "starch", "gluten tree_nuts peanuts dairy lactose sesame soy"),
    "granola": (_G, "starch", "gluten tree_nuts peanuts dairy lactose sesame soy"),
    "cornflakes": (_G, "starch", "gluten"),
    "bread-white": (_G, "starch", "gluten soy sesame"),
    "bread-wholemeal": (_G, "starch", "gluten soy sesame"),
    "sourdough": (_G, "starch", "gluten"),
    "baguette": (_G, "starch", "gluten"),
    "wrap": (_G, "starch", "gluten soy dairy lactose"),
    "bagel": (_G, "starch", "gluten sesame"),
    "croissant": (_G, "starch", f"gluten {_DAIRY} eggs"),
    "crispbread": (_G, "starch", "gluten sesame"),
    "rice-white": (_G, "starch", ""),
    "rice-white-dry": (_G, "starch", ""),
    "rice-brown": (_G, "starch", ""),
    "rice-cake": (_G, "starch", "gluten sesame"),
    "pasta": (_G, "starch", "gluten"),
    "pasta-dry": (_G, "starch", "gluten"),
    "pasta-wholewheat": (_G, "starch", "gluten"),
    "noodles": (_G, "starch", "gluten eggs"),
    "couscous": (_G, "starch", "gluten"),
    "quinoa": (_G, "starch", ""),
    "potato": (_G, "starch", ""),
    "potato-baked": (_G, "starch", ""),
    "mashed-potato": (_G, "starch", _DAIRY),
    "fries": (_G, "starch", "gluten"),
    "sweet-potato": (_G, "starch", ""),
    # Meat, fish and vegetarian protein
    "chicken-breast": (_G, "protein", ""),
    "chicken-breast-raw": (_G, "protein", ""),
    "chicken-thigh": (_G, "protein", ""),
    "turkey": (_G, "protein", ""),
    "beef-mince": (_G, "protein", ""),
    "mince-mixed": (_G, "protein", ""),
    "burger": (_G, "protein", "gluten"),
    "steak": (_G, "protein", ""),
    "pork-tenderloin": (_G, "protein", ""),
    "pork-chop": (_G, "protein", ""),
    "bacon": (_G, "protein", ""),
    "ham": (_G, "protein", "dairy lactose"),
    "salami": (_G, "protein", "dairy lactose mustard"),
    "sausage": (_G, "protein", f"gluten {_DAIRY} mustard celery"),
    "smoked-sausage": (_G, "protein", f"gluten {_DAIRY} mustard celery"),
    "salmon": (_G, "protein", "fish"),
    "smoked-salmon": (_G, "protein", "fish"),
    "tuna": (_G, "protein", "fish"),
    "tuna-oil": (_G, "protein", "fish"),
    "cod": (_G, "protein", "fish"),
    "shrimp": (_G, "protein", "shellfish"),
    "mackerel": (_G, "protein", "fish"),
    "herring": (_G, "protein", "fish"),
    "tofu": (_G, "protein", "soy"),
    "tempeh": (_G, "protein", "soy gluten"),
    "falafel": (_G, "protein", "sesame gluten"),
    "veggie-burger": (_G, "protein", "soy gluten celery eggs dairy lactose mustard"),
    # Beans, lentils and spreads
    "lentils": (_G, "protein", ""),
    "chickpeas": (_G, "protein", ""),
    "kidney-beans": (_G, "protein", ""),
    "black-beans": (_G, "protein", ""),
    "baked-beans": (_G, "protein", "gluten"),
    "peas": (_G, "produce", ""),
    "edamame": (_G, "protein", "soy"),
    "hummus": (_C, "other", "sesame"),
    "peanut-butter": (_C, "other", "peanuts"),
    # Vegetables
    "broccoli": (_G, "produce", ""),
    "cauliflower": (_G, "produce", ""),
    "green-beans": (_G, "produce", ""),
    "spinach": (_G, "produce", ""),
    "kale": (_G, "produce", ""),
    "red-cabbage": (_G, "produce", ""),
    "carrot": (_G, "produce", ""),
    "tomato": (_G, "produce", ""),
    "cucumber": (_G, "produce", ""),
    "lettuce": (_G, "produce", ""),
    "bell-pepper": (_G, "produce", ""),
    "onion": (_G, "produce", ""),
    "mushrooms": (_G, "produce", ""),
    "courgette": (_G, "produce", ""),
    "asparagus": (_G, "produce", ""),
    "sweetcorn": (_G, "produce", ""),
    "avocado": (_G, "produce", ""),
    # Fruit
    "banana": (_G, "produce", ""),
    "apple": (_G, "produce", ""),
    "pear": (_G, "produce", ""),
    "orange": (_G, "produce", ""),
    "mandarin": (_G, "produce", ""),
    "strawberries": (_G, "produce", ""),
    "blueberries": (_G, "produce", ""),
    "raspberries": (_G, "produce", ""),
    "grapes": (_G, "produce", ""),
    "kiwi": (_G, "produce", ""),
    "mango": (_G, "produce", ""),
    "pineapple": (_G, "produce", ""),
    "watermelon": (_G, "produce", ""),
    "dates": (_G, "produce", ""),
    "raisins": (_G, "produce", ""),
    # Nuts and seeds
    "almonds": (_G, "other", "tree_nuts peanuts"),
    "walnuts": (_G, "other", "tree_nuts peanuts"),
    "peanuts": (_G, "other", "peanuts tree_nuts"),
    "cashews": (_G, "other", "tree_nuts peanuts"),
    "mixed-nuts": (_G, "other", "tree_nuts peanuts"),
    "chia": (_G, "other", ""),
    "sunflower-seeds": (_G, "other", ""),
    # Oils, sauces and sweet spreads
    "olive-oil": (_C, "other", ""),
    "sunflower-oil": (_C, "other", ""),
    "mayonnaise": (_C, "other", "eggs mustard"),
    "ketchup": (_C, "other", "celery"),
    "pesto": (_C, "other", f"{_DAIRY} tree_nuts"),
    "pasta-sauce": (_C, "other", "celery dairy lactose"),
    "soy-sauce": (_C, "other", "soy gluten"),
    "honey": (_C, "other", ""),
    "jam": (_C, "other", ""),
    "choco-spread": (_C, "treat", f"tree_nuts {_DAIRY} soy peanuts"),
    "hagelslag": (_C, "other", f"soy {_DAIRY}"),
    "sugar": (_C, "other", ""),
    # Snacks, sweets and meals
    "dark-chocolate": (_G, "treat", f"{_DAIRY} soy tree_nuts peanuts"),
    "milk-chocolate": (_G, "treat", f"{_DAIRY} soy tree_nuts peanuts"),
    "crisps": (_G, "treat", "gluten dairy lactose celery mustard soy"),
    "popcorn": (_G, "treat", "dairy lactose"),
    "biscuit": (_G, "treat", f"gluten {_DAIRY} eggs soy tree_nuts peanuts"),
    "stroopwafel": (_G, "treat", f"gluten {_DAIRY} eggs"),
    "ontbijtkoek": (_G, "treat", "gluten"),
    "cake": (_G, "treat", f"gluten eggs {_DAIRY} tree_nuts tree_nuts peanuts soy"),
    "ice-cream": (_G, "treat", f"{_DAIRY} eggs tree_nuts peanuts"),
    "muesli-bar": (_G, "other", "gluten tree_nuts peanuts soy dairy lactose sesame soy"),
    "protein-bar": (_G, "other", f"{_DAIRY} soy gluten tree_nuts peanuts eggs sesame"),
    "protein-powder": (_S, "other", f"{_DAIRY} soy"),
    "pizza": (_G, "other", f"gluten {_DAIRY}"),
    "lasagna": (_G, "other", f"gluten {_DAIRY} eggs celery"),
    "bolognese": (_G, "other", f"gluten {_DAIRY} celery"),
    "nasi": (_G, "other", "soy gluten eggs peanuts shellfish"),
    "sushi": (_G, "other", "fish soy sesame gluten shellfish eggs dairy lactose"),
    "kroket": (_G, "other", f"gluten {_DAIRY} mustard celery eggs soy"),
    "frikandel": (_G, "other", f"gluten {_DAIRY} mustard celery eggs soy"),
    # Drinks
    "orange-juice": (_D, "other", ""),
    "apple-juice": (_D, "other", ""),
    "cola": (_D, "other", ""),
    "cola-zero": (_D, "other", ""),
    "beer": (_D, "other", "gluten"),
    "wine-red": (_D, "other", ""),
    "wine-white": (_D, "other", ""),
    "coffee": (_D, "other", ""),
    "cappuccino": (_D, "dairy", _DAIRY),
    "latte": (_D, "dairy", _DAIRY),
    "tea": (_D, "other", ""),
}
# Composite foods: ingredients are unknown, so they are unsafe for anyone avoiding a free-text food.
_COMPOSITE = frozenset(['burger', 'sausage', 'smoked-sausage', 'falafel', 'veggie-burger', 'baked-beans', 'mashed-potato', 'pizza', 'lasagna', 'bolognese', 'nasi', 'sushi', 'kroket', 'frikandel', 'muesli', 'granola', 'muesli-bar', 'protein-bar', 'cake', 'biscuit', 'stroopwafel', 'ontbijtkoek', 'ice-cream', 'hagelslag', 'choco-spread'])
assert set(_META) == set(_FOODS), "every common food needs group, category and allergen tags"


def all_foods() -> list[dict]:
    """Every common food with `group`, `category` and `allergens` (a frozenset; empty = none)."""
    out = []
    for k in _FOODS:
        group, category, tags = _META[k]
        out.append({**_entry(k), "group": group, "category": category, "allergens": frozenset(tags.split()),
                    "composite": k in _COMPOSITE})
    return out


def get(key: str) -> dict | None:
    return _entry(key) if key in _FOODS else None


def search(query: str, limit: int = 8) -> list[dict]:
    """Every word of the query must start a word of the name or an alias. Names that start with the
    query come first; otherwise list order wins (the basic item is listed first in each group)."""
    q = _norm(query)
    if len(q) < 2:
        return []
    terms = q.split()
    hits = []
    for order, (key, (name, words)) in enumerate(_INDEX.items()):
        if all(any(w.startswith(t) for w in words) for t in terms):
            hits.append((0 if name.startswith(q) else 1, order, key))
    return [_entry(key) for *_, key in sorted(hits)[:limit]]


def count() -> int:
    return len(_FOODS)
