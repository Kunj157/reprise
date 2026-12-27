# The film

`film.js` draws each moment of the film from recordings: `site/data/chain.json` is one run of the workflow "Whole chain", and `site/data/real.json` is a real drive.

```bash
uv run --with rosbags --with opencv-python-headless python site/real.py BAG FRAMES_FOLDER   # real drive
uv run python site/chain.py ARTIFACT_FOLDER                                                  # artifact "chain"
uv run --with scipy python film/music.py music.wav
npm install --no-save playwright-core
CHROME=/path/to/chrome node film/render.mjs film.mp4 FRAMES_FOLDER
ffmpeg -i film.mp4 -i music.wav -c:v copy -c:a aac -shortest reprise.mp4
```

`node film/render.mjs --stills FOLDER FRAMES_FOLDER 12 40` draws single pictures at these seconds.
