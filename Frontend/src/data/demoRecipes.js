/**
 * Sample family recipes used ONLY for the Home page showcase
 * and clearly-labeled Demo Mode previews when the user opts in.
 * Never returned as a fake API response.
 */
export const DEMO_RECIPES = [
  {
    id: 'demo-dal-makhani',
    isDemo: true,
    recipe_name: 'Nani’s Overnight Dal Makhani',
    cook_name: 'Harpreet Kaur (Nani)',
    language: 'Hindi',
    region: 'Amritsar, Punjab',
    prep_time: 'Overnight soak + 2 hrs',
    servings: '6 servings',
    image_url: '/images/recipe-dal-makhani.jpg',
    story:
      'Simmered slowly on a low flame while the afternoon tea is brewed, finished with hand-churned white butter and crushed kasuri methi.',
    ingredients: [
      { name: 'Whole black urad dal', quantity: '1 cup', notes: 'Soaked overnight, rubbed clean' },
      { name: 'Rajma (red kidney beans)', quantity: '2 tbsp', notes: 'Soaked with the dal' },
      { name: 'White unsalted butter (makkhan)', quantity: '4 tbsp', notes: 'Divided; add half at the end' },
      { name: 'Fresh tomato puree', quantity: '1.5 cups', notes: 'Blended deseeded ripe tomatoes' },
      { name: 'Ginger-garlic paste', quantity: '1.5 tbsp', notes: 'Freshly pounded in mortar' },
      { name: 'Kashmiri red chilli powder', quantity: '1.5 tsp', notes: 'For warm colour, not harsh heat' },
      { name: 'Kasuri methi', quantity: '1 tbsp', notes: 'Lightly roasted on tawa and crushed' },
      { name: 'Fresh cream', quantity: '3 tbsp', notes: 'Optional finishing swirl' },
    ],
    instructions: [
      {
        step_number: 1,
        title: 'Wash & slow-simmer the lentils',
        description:
          'Rub the soaked urad dal between your palms until the water runs mostly clear. Simmer with rajma, a pinch of salt, and 4 cups of water until the grains burst softly between two fingers.',
        timestamp: '01:12',
        visual_cue: 'Dal skins split slightly and water turns creamy-grey rather than clear.',
      },
      {
        step_number: 2,
        title: 'Bhuno the tomato-butter masala',
        description:
          'Melt half the butter in a heavy handi. Sauté ginger-garlic paste until the raw aroma disappears, then stir in Kashmiri chilli and tomato puree.',
        timestamp: '03:48',
        visual_cue: 'Glossy orange butter droplets begin separating along the edges of the handi.',
      },
      {
        step_number: 3,
        title: 'Mash lightly & finish on dum',
        description:
          'Fold the cooked dal into the masala. Gently mash a quarter of the dal against the pot wall with the back of a wooden ladle. Simmer 35 minutes, stirring often, then finish with remaining butter and crushed kasuri methi.',
        timestamp: '06:25',
        visual_cue: 'Velvety sheen coats the back of the ladle without separating.',
      },
    ],
    traditional_tips: [
      '“Never rush dal on high heat—taste it with a spoon; when it coats your tongue like velvet, it is ready.”',
      'Warm the kasuri methi on the lid of the simmering pot for 30 seconds before crushing between your palms.',
    ],
    missing_info_warnings: [
      'Exact salt quantity was added “andaaz se” (by eye) at 02:14 — adjust to taste after simmering.',
    ],
  },
  {
    id: 'demo-masala-dosa',
    isDemo: true,
    recipe_name: 'Amma’s Crispy Masala Dosa',
    cook_name: 'Lakshmi Subramanian (Amma)',
    language: 'English',
    region: 'Udupi, Karnataka',
    prep_time: 'Ferment overnight + 25 mins',
    servings: '8 dosas',
    image_url: '/images/recipe-masala-dosa.jpg',
    story:
      'Sunday morning breakfast ritual—fermented with a spoonful of soaked fenugreek seeds for that unmistakable golden lace and crisp edge.',
    ingredients: [
      { name: 'Sona masoori / parboiled rice', quantity: '3 cups', notes: 'Soaked 5 hours' },
      { name: 'Whole urad dal (husked)', quantity: '1 cup', notes: 'Soaked 4 hours' },
      { name: 'Methi (fenugreek) seeds', quantity: '1 tsp', notes: 'Soaked with urad dal' },
      { name: 'Thick poha (flattened rice)', quantity: '1/3 cup', notes: 'Rinsed before grinding' },
      { name: 'Boiled potatoes', quantity: '4 medium', notes: 'Roughly broken by hand, not pureed' },
      { name: 'Mustard seeds, chana dal & curry leaves', quantity: 'For tempering', notes: '1 tsp each' },
      { name: 'Ghee', quantity: 'As needed', notes: 'Drizzled around dosa edges' },
    ],
    instructions: [
      {
        step_number: 1,
        title: 'Grind & check batter ribbon',
        description:
          'Grind urad dal with ice-cold water until airy and fluffy, then grind rice slightly coarse. Fold together with salt by hand and ferment overnight.',
        timestamp: '00:54',
        visual_cue: 'Batter rises to nearly double and leaves tiny air pockets when scooped.',
      },
      {
        step_number: 2,
        title: 'Temper the potato palya',
        description:
          'Crack mustard seeds and chana dal in warm oil, add curry leaves, slit green chillies, and sliced onions until translucent. Toss in turmeric and hand-crushed potatoes.',
        timestamp: '02:40',
        visual_cue: 'Onions turn soft and pale gold without browning at the tips.',
      },
      {
        step_number: 3,
        title: 'Season the tawa & spread thin',
        description:
          'Sprinkle water on a hot cast-iron tawa and wipe with a halved onion dipped in oil. Pour one ladle of batter in the center and spiral outward briskly.',
        timestamp: '04:18',
        visual_cue: 'Golden-brown lace forms along the rim as ghee bubbles through.',
      },
    ],
    traditional_tips: [
      'Mixing the batter with a clean hand introduces warmth that helps fermentation in cooler weather.',
      'Lower the flame right before pouring the batter so it spreads cleanly without sticking to the ladle.',
    ],
    missing_info_warnings: [
      'Water ratio for batter thinning at 03:55 was demonstrated visually—aim for pouring consistency like thin pancake batter.',
    ],
  },
  {
    id: 'demo-awadhi-biryani',
    isDemo: true,
    recipe_name: 'Dadi’s Saffron Handi Biryani',
    cook_name: 'Zainab Begum (Dadi)',
    language: 'Hindi',
    region: 'Lucknow, Uttar Pradesh',
    prep_time: '1 hr 30 mins',
    servings: '6 servings',
    image_url: '/images/recipe-biryani.jpg',
    story:
      'Layered in an earthen clay handi sealed with wheat dough, perfumed with saffron-steeped milk and kewra water for Eid afternoons.',
    ingredients: [
      { name: 'Aged basmati rice', quantity: '2.5 cups', notes: 'Soaked 45 minutes' },
      { name: 'Saffron strands (kesar)', quantity: '1 generous pinch', notes: 'Steeped in 1/4 cup warm milk' },
      { name: 'Fried onions (birista)', quantity: '1.5 cups', notes: 'Crisp golden, never dark' },
      { name: 'Whole spices (bay leaf, green cardamom, mace)', quantity: '1 potli', notes: 'Tied in muslin cloth' },
      { name: 'Kewra water', quantity: '1 tsp', notes: 'Sprinkled before sealing' },
      { name: 'Fresh mint & coriander leaves', quantity: '1/2 cup each', notes: 'Torn by hand' },
    ],
    instructions: [
      {
        step_number: 1,
        title: 'Parboil rice with whole spice potli',
        description:
          'Boil salted water with the muslin spice bundle. Cook soaked basmati until 75% done—the grain should still have a faint firm core when pressed.',
        timestamp: '02:05',
        visual_cue: 'Grains elongate and dance upward at the surface; snaps into 3 pieces if bent.',
      },
      {
        step_number: 2,
        title: 'Layer with birista, herbs & saffron milk',
        description:
          'Alternate layers of spiced yakhni base, drained rice, torn mint, crisp birista, and warm saffron milk inside the clay handi.',
        timestamp: '05:19',
        visual_cue: 'Alternating ivory and amber streaks across the top layer of rice.',
      },
      {
        step_number: 3,
        title: 'Seal & dum cook over gentle heat',
        description:
          'Seal the clay lid with rolled wheat dough and rest the handi over a heavy tawa on the lowest flame for 25 minutes.',
        timestamp: '07:42',
        visual_cue: 'Aromatic steam escapes immediately when the dough seal is cracked open.',
      },
    ],
    traditional_tips: [
      'Always soak aged basmati gently without stirring too much so the long grains do not snap.',
      'Let the handi rest 10 minutes off the flame before breaking the seal so the steam settles evenly.',
    ],
    missing_info_warnings: [],
  },
];
