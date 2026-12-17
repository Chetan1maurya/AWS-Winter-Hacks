You are a senior UI/UX engineer specializing in premium
consumer applications.

Build the complete Andaaz Se frontend.

PRODUCT:
Andaaz Se preserves traditional family recipes by converting
cooking recordings into structured recipes using AI.

DESIGN DIRECTION:

Create a warm, emotional, premium Indian cooking experience.

Colors:
- Warm cream background
- Burnt orange primary accent
- Deep brown typography
- Muted sage green secondary accent

Design:
- Premium editorial typography
- Beautiful food photography
- Rounded cards
- Subtle shadows
- Generous whitespace
- Mobile-first responsive design

DO NOT make it look like a generic AI chatbot.

PAGES:

1. HOME
- Andaaz Se branding.
- Headline: "Every recipe has a story."
- Supporting text explaining the product.
- Upload Your First Recipe CTA.
- Featured family recipes.
- How it works section.

2. UPLOAD
- Drag-and-drop video uploader.
- File browser.
- Accepted formats: MP4, MOV, MP3, WAV.
- File size and format validation.
- Recipe name input.
- Cook's name input.
- Language selection:
  Hindi, English, Automatic.
- Upload progress.
- Submit button.

3. PROCESSING
- Display uploaded video.
- Show processing stages:
  Uploading, Transcribing, Understanding Visuals,
  Generating Recipe, Completed.
- Progress indicator.
- Human-readable status messages.
- Poll backend for actual job status.
- Do not simulate successful processing.

4. RECIPE
- Recipe name and cook's name.
- Ingredients list.
- Cooking instructions.
- Visual cues.
- Timestamp references.
- Traditional tips.
- Missing information warnings.
- Edit recipe button.
- Save recipe button.

5. LIBRARY
- Saved recipes.
- Search recipes.
- Filter by language.
- Display recipe cards.

6. RESPONSIVE NAVIGATION
- Home
- My Recipes
- Create Recipe

TECHNICAL REQUIREMENTS:

- Use reusable components.
- Use Axios for API communication.
- Keep API base URL in environment variables.
- Implement loading and error states.
- Create reusable toast notifications.
- Never hardcode generated recipe content.
- Never create fake successful API responses.
- Use sample data only in a clearly labeled demo mode.

DELIVERABLE:
A complete frontend ready to connect to FastAPI.

Test all routes and responsive layouts.
