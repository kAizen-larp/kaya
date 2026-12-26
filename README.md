# Kaya

![Kaya talking to me](docs/kaya-speaking.png)

I clap, say "wake up Kaya", and my laptop wakes up as my own assistant.

I grew up watching Iron Man, with Jarvis answering Tony and Ultron being terrifying, and I always wanted one of my own. So I'm building mine, for fun and exactly the way I like it. Mine is called Kaya, she's a she, and she's a little bit anime. Because why not?

🚧 Work in progress. This is a personal project, and it changes whenever I think of something new.

## What it does

- **Wakes on a clap and a phrase.** Kaya starts silently with Windows and shows nothing. Clap, then say "wake up Kaya" within six seconds. It works with Claude closed too: she starts it herself.
- **Has a face.** She wears the character I made for my [desktop AI companion](https://github.com/kAizen-larp/desktop-ai-companion). The two started as separate projects, and now they're one. She opens her eyes when she wakes, tilts her head when I talk, nods on the words she stresses and glances at her task list when it changes.
- **Moves her lips to her voice.** Her mouth makes different shapes for "aa", "ee", "oo" and "s".
- **Has feelings.** She blushes when I say something sweet and tucks her hair behind her ear, laughs at a joke, gets sleepy at "good night", and can look happy, excited, surprised, sad, pouty or thoughtful. I can also just ask: "show me a sad face".
- **Shows our talk.** The ring behind her is the last minute of the conversation: amber for her, pale for me.
- **Shows her work.** Four points at most, bottom left: a tick for done, a spinning circle for what she's on, an empty circle for what's left. Battery, time and weather are top right. Nothing else, so the screen stays calm.
- **Gets out of the way.** When something needs my approval, she shrinks into the corner and comes back afterwards. She never approves anything for me.
- **Can take a look.** When I ask, she takes a single camera picture during a call. This part is new and still being tested.

![The wake-up screen](docs/kaya-waking.png)

## What she runs on

Kaya is the ears, the face and the launcher. The conversation itself is a voice call in the Claude desktop app, which runs behind her screen. I didn't build the AI model or the voice.

```
clap ──► "wake up Kaya" (offline, Vosk) ──► Kaya's screen opens
                                                 │
                       starts a voice call in Claude, behind it
                                                 │
speaker sound ──► mouth shapes ──► her face ◄── call state, task list
```

| File | What it does |
|---|---|
| `engine.py` | Hears the clap and the phrase |
| `kaya.py` | The app: windows, microphone, call session |
| `open_claude.py` | Opens Claude and starts voice mode |
| `senses.py` | Follows the call: who is talking, approvals, hang-up |
| `lips.py` | Turns the sound of her voice into mouth shapes |
| `feelings.py` | Turns phrases and tone into a feeling |
| `weather.py` | Weather for the city in `city.txt` |
| `ui/face.js` | Her face: one drawing, bent live on the graphics card |
| `ui/index.html` | The rest of the screen |
| `make_face.py` | Cuts out and enlarges the drawings she needs |

## How her face works

Her face is one drawing. A second one lends its closed eyelids, and a third lends the hand that tucks her hair. Everything else is a shader that bends the picture. It opens the lips along their own seam, drops the jaw and lets the hair swing behind. A depth map tells it how near each part is, so a small turn moves her nose further than her ears, like a solid head.

She only looks a little to each side, on purpose. In five minutes of simulated talking and listening, the space between her eyes changed by less than 2%.

For the lips, `lips.py` listens to the laptop's own sound output and finds the voice's first two resonances. A high first one means an open jaw. The second one tells "ee" from "oo". Hiss means teeth.

![Her feelings](docs/kaya-feelings.png)

Her feelings come from two places. `feelings.py` listens for about 320 short phrases, from either of us, and checks how they were said. It compares pitch, movement and loudness with that person's usual, so "that's funny" in a flat voice gets no laugh, and neither does "that's not funny". It matches phrases and tone, not full meaning. `lips.py` compares her pitch and loudness with her usual, so a lively voice lifts her brows and a soft one settles her.

## Set it up (Windows)

You need the Claude desktop app, signed in.

1. Download this repo and put the folder somewhere permanent.
2. Double-click `install.bat`. It makes a private Python environment, downloads a 40 MB offline speech model and adds Kaya to your startup.
3. Clap, and say "wake up Kaya".

Open the Kaya icon on the desktop to pause or quit. Every wake opens a new chat. To always land in the same one, put its link in a file called `chat.txt`. Put your own city in `city.txt`. If claps are missed, raise `SENSITIVITY` in `kaya.py`.

## Privacy

- The clap and the wake phrase are recognised on the laptop. Kaya never saves or sends audio.
- Feelings are picked up on the laptop too. Only the feeling is kept, never the words.
- During a call she also analyses the laptop's sound output to move her lips. That sound stays in memory for a fraction of a second.
- For the weather, only the city goes out, to [Open-Meteo](https://open-meteo.com).
- Once the call starts, Claude hears you as in any voice call.
- The camera stays off unless she is asked to look. That one picture is deleted from the laptop after two minutes, but Claude sees it in the chat.

## Things that went wrong

- **Her first name was Nex.** Speech recognition kept writing "next", so she got a new one.
- **A clap is not just a loud noise.** Speech, coughs and thumps are loud too. The detector checks for a sudden start, a bright sound and a fast fade, all within 140 ms.
- **The first lip sync was bad.** It faded between six pictures by loudness, so the lips ghosted. Bending one drawing and listening to the vowels fixed both.
- **Turning her head all the way.** I tried a ready-made 3D head, but it wasn't her. Then I tried blending drawings from the front, the side and the original angle. Each drawing had its own proportions, so her eyes drifted apart and her hair jumped at every switch. Now she stays one drawing.
- **She missed simple requests.** "Show me a sad face" did nothing, because it wasn't on her list. Now every feeling can be asked for by name.
- **She laughed at everything.** At first a single misheard phrase was enough, and silence made her doze off. Now the words and the tone have to agree, and the same feeling can't come straight back.
- **The chat fooled the launcher.** Our messages contained words like "end this call", and she thought a call was already running. She now ignores buttons named after messages.
- **A crash with no console.** The helper that follows the call died on import, because a library tried to write to a console that didn't exist.

## Next

- [ ] Next class on the screen
- [ ] Speak first, without being asked
- [ ] Finish the camera look
- [x] Her face, moves, feelings and lip sync
- [x] Silent startup

## License

Copyright © 2026 Kritarth Jain. All rights reserved. The code and character art are public to view, but may not be copied, reused or redistributed without permission. See [LICENSE](LICENSE).

A fan project. Not affiliated with Marvel or Anthropic.
