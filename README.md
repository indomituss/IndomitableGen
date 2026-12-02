

## IndomitusGen Studio


Pick 15, 30, or 60 seconds, or enter a custom duration of 8 to 120 seconds.
The studio tries Claude Sonnet first for reel scripts and falls back to ChatGPT
Astra through Codex if Claude is unavailable or cannot produce a usable script.
Install the Codex CLI and sign in on the machine running the studio. ChatGPT
Astra also refines the shot prompts in one call, and Gemini creates the images. Narration runs before paid visuals. The optional
Veo opening adds a four-second shot with generated scene audio. Remaining shots
use animated stills. Configure the existing Vertex key in the local environment.
Set VERTEX_PROJECT if using another project.

The studio shows estimated generation spend and reuses saved scripts, prompts,
narration, and successful frames. An accepted Veo operation is also saved so a
status timeout can resume without a duplicate paid submission. A local cap is
checked before paid requests. Google billing and trial credit attribution are
reported separately by Google.

Import videos or generate a reel, then trim, split, reorder, caption, adjust
speed and volume, add a soundtrack, and export a vertical MP4. Browser storage
saves the timeline and soundtrack settings, and media stays in the local output
folder. The final export includes the soundtrack mix and caption overlays.
