---
name: youtube-image-gen
description: Generate images for each timestamp in a YouTube script. Parses the script, creates one image per timestamp in MS Paint beginner drawing style (stickmen, simple shapes, wobbly lines, white background, flat colors), 16:9 horizontal format. Uses Together AI API (FLUX schnell, ~$0.0027/image) by default. Triggers on requests like "generate images for my YouTube script", "create images for each timestamp", "make script images", or any request to create images per script timestamp.
---

# YouTube Script Image Generator

This skill generates one image per timestamp in a YouTube script — each image visually illustrates what the narrator says at that exact moment. The style is extremely simple beginner MS Paint drawings (stickmen, wobbly lines, flat colors, white background), 16:9 horizontal.

## Prerequisites

- Python 3 installed
- `requests` package (`pip install requests`)
- Together AI API key (conta gratuita em https://api.together.ai → Settings → API Keys)
- The script `generate_images.py` must be in the same directory as this skill
- `.env` file with `TOGETHER_API_KEY` in the project root or skill directory

## What This Skill Does

1. Reads the user's YouTube script
2. Extracts all timestamps (e.g., 0:00, 0:03, 0:07...)
3. Generates one detailed image prompt per timestamp in MS Paint beginner style
4. Saves all prompts to a JSON file
5. Runs `generate_images.py` to call the Together AI API (ou outro backend à escolha)
6. Reports results — all images saved in `./output/`

---

## Step-by-Step Flow

### Step 1: Get the Script

Ask the user to paste their YouTube script with timestamps. If they provide a file path, read it.

The script format expected:
```
0:00 - Texto do narrador aqui
0:03 - Mais texto do narrador
0:07 - Etc.
```

If the script has no timestamps but has line breaks/paragraphs, propose to add estimated timestamps (one image every 15-30 seconds of video, assuming ~3 words/second narration pace).

### Step 2: Parse Timestamps

Extract every timestamp and its corresponding text. Store as:
```
[
  {"timestamp": "0:00", "text": "..."},
  {"timestamp": "0:03", "text": "..."},
  ...
]
```

### Step 3: Generate Image Prompts

For each timestamp, create a detailed image generation prompt that follows this EXACT specification:

**STYLE REQUIREMENTS (CRITICAL — must be in every prompt):**

```
The image style must look like extremely simple beginner drawings made in MS Paint. It should look like someone who is not good at drawing created it quickly by hand.

Use a very simple stickman / childish drawing style:
- White background
- Thick, uneven black outlines
- Wobbly hand-drawn lines
- Stick figure humans with round heads and line bodies
- Simple dot eyes or circle eyes
- Very basic facial expressions
- Flat colors only — green, brown, gray, red, yellow, orange, blue
- No realistic shading
- No 3D
- No cinematic lighting
- No realistic cartoon style
- No Disney style
- No anime style
- No polished illustration style
- No professional vector art
- No highly detailed backgrounds
- No complex textures
- No realistic humans
- No glossy or modern design

The drawings should feel amateur, funny, simple, and intentionally bad, like a noob drew them in Paint. Objects drawn with basic shapes: squares, circles, rectangles, arrows, simple boxes, stickmen, question marks.

Red arrows or red question marks when needed.
Handwritten text only when it helps explain the idea. If text appears, it must be spelled correctly, short, and easy to read.
Keep compositions clear and simple. Mostly white empty space.

FORMAT: Horizontal 16:9 for YouTube video format. Clean, readable, centered. Leave enough space around objects. No glitches, broken anatomy, or weird extra details.
```

**INSIDE EACH PROMPT, add the specific scene:**
```
The image should illustrate: [WHAT THE NARRATOR SAYS AT THIS TIMESTAMP]
```

**PROMPT STRUCTURE (use this exact template for every image):**
```
Extremely simple beginner MS Paint drawing on white background. Thick wobbly black outlines, stick figure style with round head and dot eyes, basic shapes only, flat colors, intentionally amateur and funny childish style, no shading, no 3D, 16:9 horizontal format. The drawing shows: [SPECIFIC SCENE DESCRIPTION based on the timestamp text]. Clean composition with lots of white empty space.
```

### Step 4: Show Prompts to User

Display a table of all timestamps with a 1-line summary of what each image will show. Ask the user:
- Are the image scenes correct?
- Any changes needed?
- Confirm to proceed with generation?

**IMPORTANT**: Tell the user how many images will be generated and the estimated cost (~$0.0027/image via Together AI, o backend default).

### Step 5: Save JSON and Generate

Write all prompts to a JSON file:
```json
[
  {"timestamp": "0:00", "prompt": "Extremely simple beginner MS Paint drawing..."},
  {"timestamp": "0:03", "prompt": "Extremely simple beginner MS Paint drawing..."}
]
```

Save as `prompts.json` in the project directory.

Then run:
```bash
python youtube-image-gen/generate_images.py prompts.json --output-dir ./output
```

To use a different backend:
```bash
python youtube-image-gen/generate_images.py prompts.json --backend bfl        # Black Forest Labs
python youtube-image-gen/generate_images.py prompts.json --backend replicate  # Replicate
python youtube-image-gen/generate_images.py prompts.json --backend openai     # DALL-E 3
```

### Step 6: Verify Results

After generation:
- List all generated images
- Check for any failures
- If any images failed, offer to retry just those
- Tell the user where the images are saved

---

## Important Rules

1. **One image per timestamp** — never skip or combine timestamps
2. **Every prompt must include the full MS Paint style specification** — this is critical for consistent style
3. **The specific scene at each timestamp must be accurately illustrated** — read the narrator's text carefully
4. **Always confirm with user before running generation** — real money is spent (though very little)
5. **Timestamps map to filenames** — `0:00.png`, `0:03.png`, `0:07.png`, etc.
6. **Keep prompts detailed about what to DRAW** — describe the composition, not just "a stickman"

---

## Error Handling

- **No Together API key**: Create at https://api.together.ai (Settings → API Keys), set `TOGETHER_API_KEY=...` in `.env`
- **No BFL API key**: Create at https://dashboard.bfl.ai (API → Keys), add credits, set `BFL_API_KEY=...` in `.env`
- **No Replicate token**: Create at https://replicate.com/account/api-tokens, set `REPLICATE_API_TOKEN=...` in `.env`
- **Python not found**: Tell user to install Python 3
- **requests package missing**: Run `pip install requests`
- **Generation failed for some images**: Show which failed, offer to retry
- **Script has no timestamps**: Propose adding timestamps based on text length

---

## Available API Backends

| Backend | Flag | Preço/img | Registo |
|---|---|---|---|
| **Together AI** (default) | (não precisa) | ~$0.0027 | https://api.together.ai |
| **Replicate** | `--backend replicate` | ~$0.003 | https://replicate.com |
| **Black Forest Labs** | `--backend bfl` | ~$0.014 | https://dashboard.bfl.ai |
| **Stability AI** | `--backend stability` | ~$0.01 | https://stability.ai |
| **OpenAI DALL-E 3** | `--backend openai` | $0.04-0.08 | https://platform.openai.com |

Cada backend precisa da respetiva env var no `.env`:
- Together → `TOGETHER_API_KEY`
- Replicate → `REPLICATE_API_TOKEN`
- BFL → `BFL_API_KEY`
- Stability → `STABILITY_API_KEY`
- OpenAI → `OPENAI_API_KEY`

O user pode especificar qual backend usar ao pedir a geração.
